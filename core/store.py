import csv, pathlib, logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)
CST = timezone(timedelta(hours=8))
FIELDS = ["mid", "published_at", "author", "author_uid", "contents"]


def filter_by_date(posts: list[dict], start_str: str | None, end_str: str | None) -> list[dict]:
    if not start_str and not end_str:
        return posts
    start_dt = None
    end_dt = None
    if start_str:
        start_dt = datetime.strptime(start_str, "%Y%m%d").replace(tzinfo=CST)
    if end_str:
        end_dt = datetime.strptime(end_str, "%Y%m%d").replace(tzinfo=CST) + timedelta(days=1)
    result = []
    for p in posts:
        raw = p.get("published_at")
        if not raw:
            continue
        try:
            dt = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST)
        except (ValueError, TypeError):
            continue
        if start_dt and dt < start_dt:
            continue
        if end_dt and dt >= end_dt:
            continue
        result.append(p)
    return result


def truncate(posts: list[dict], count: int | None) -> list[dict]:
    if count is not None and count > 0:
        return posts[:count]
    return posts


def write_csv(posts: list[dict], keywords: list[str]):
    now = datetime.now(CST)
    ts = now.strftime("%y%m%d-%H%M%S")
    tz = now.strftime("%z")
    kw_slug = "_".join(keywords)[:80]
    dir_name = f"{ts}-{tz}-{kw_slug}"
    out_dir = pathlib.Path("data") / "raw" / dir_name
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"weibo_{ts}-{tz}.csv"
    logger.info("writing %d posts to %s", len(posts), csv_path)
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for p in posts:
            w.writerow({k: p.get(k, "") for k in FIELDS})
    return csv_path
