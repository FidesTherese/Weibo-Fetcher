#!/usr/bin/env python3
import logging, sys
from datetime import datetime, timezone, timedelta

from core.cli import parse_args
from auth.cookie_manager import ensure_cookies, save_cookies, refresh
from core.fetcher import WeiboFetcher
from core.parser import parse_page, parse_date
from core.dedup import merge
from core.store import filter_by_date, truncate, write_csv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("weibo_fetcher")
CST = timezone(timedelta(hours=8))


def main():
    args = parse_args()
    log.info("keywords=%s start=%s end=%s count=%s",
             args.keywords, args.start_date, args.end_date, args.count)

    log.info("bootstraping visitor cookies…")
    cookies = ensure_cookies()
    log.info("cookies loaded: %s", list(cookies.keys()))

    fetcher = WeiboFetcher(cookies)
    all_batches = []
    seen = set()

    is_count_mode = args.count is not None
    total_wanted = args.count if is_count_mode else 999999
    max_pages = 20  # ~200 posts per keyword — enough for research

    # Parse date boundaries for early stopping
    start_dt = None
    if args.start_date and not is_count_mode:
        start_dt = datetime.strptime(args.start_date, "%Y%m%d").replace(tzinfo=CST)

    for kw in args.keywords:
        log.info("searching keyword: %s", kw)
        page_num = 0
        pages_out_of_range = 0
        for raw in fetcher.search_all(kw, max_pages=max_pages):
            page_num += 1
            if raw.get("ok") != 1:
                err = raw.get("error")
                if err == "visitor_system":
                    log.warning("visitor cookie expired, refreshing…")
                    cookies = refresh()
                    save_cookies(cookies)
                    fetcher = WeiboFetcher(cookies)
                    log.info("cookies refreshed — retrying page %d", page_num)
                    continue
                log.warning("stopping: %s", err)
                break

            posts = parse_page(raw, fetcher=fetcher)
            if not posts:
                log.info("  page %d: no posts, stopping", page_num)
                break

            new_posts = [p for p in posts if p["mid"] not in seen]
            if new_posts:
                for p in new_posts:
                    seen.add(p["mid"])
                all_batches.append(new_posts)
                log.info("  page %d: %d new (%d total)", page_num, len(new_posts), len(seen))

            # Early stopping for date mode: if 5 consecutive pages have no posts in range, stop
            if start_dt and not is_count_mode:
                page_has_recent = any(
                    p.get("published_at") and
                    datetime.strptime(p["published_at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST) >= start_dt
                    for p in new_posts
                )
                if page_has_recent:
                    pages_out_of_range = 0
                else:
                    pages_out_of_range += 1
                    if pages_out_of_range >= 5:
                        log.info("  5 consecutive pages out of range, moving on")
                        break

            if is_count_mode and len(seen) >= total_wanted:
                log.info("reached target count %d, stopping", total_wanted)
                break

        if is_count_mode and len(seen) >= total_wanted:
            break

    log.info("merging OR results…")
    merged = merge(all_batches)
    log.info("total unique posts: %d", len(merged))

    if is_count_mode:
        merged = truncate(merged, args.count)
    else:
        merged = filter_by_date(merged, args.start_date, args.end_date)
    log.info("final: %d posts", len(merged))

    if merged:
        csv_path = write_csv(merged, args.keywords)
        log.info("done → %s", csv_path)
    else:
        log.warning("no posts collected")


if __name__ == "__main__":
    main()
