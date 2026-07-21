import re, html, logging
from datetime import datetime, timezone, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

CST = timezone(timedelta(hours=8))

DATE_FORMAT = "%a %b %d %H:%M:%S %z %Y"
TAG_RE = re.compile(r"<[^>]+>")


def parse_date(raw: str) -> Optional[str]:
    if not raw:
        return None
    try:
        dt = datetime.strptime(raw, DATE_FORMAT)
        return dt.astimezone(CST).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        logger.warning("cannot parse date: %r", raw)
        return None


def clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = TAG_RE.sub("", raw)
    text = html.unescape(text)
    text = text.replace("\n", " ").replace("\r", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_mblog(card: dict) -> Optional[dict]:
    ct = card.get("card_type")
    if ct == 9:
        return card.get("mblog")
    if ct == 11:
        for sub in card.get("card_group", []):
            mb = sub.get("mblog")
            if mb:
                return mb
    return None


def needs_long_text(text: str, mblog: dict) -> bool:
    if mblog.get("isLongText") == 1:
        return True
    stripped = text.rstrip()
    if stripped.endswith("...全文") or stripped.endswith("全文"):
        return True
    return False


def parse_page(json_data: dict, fetcher=None, longtext_delay: float = 1.0) -> list[dict]:
    posts = []
    if json_data.get("ok") != 1:
        return posts
    cards = json_data.get("data", {}).get("cards", [])
    for card in cards:
        mblog = extract_mblog(card)
        if not mblog:
            continue
        user = mblog.get("user") or {}
        raw_date = mblog.get("created_at", "")
        mid = str(mblog.get("mid") or mblog.get("id") or "")
        text = mblog.get("text", "")

        if needs_long_text(text, mblog) and fetcher:
            import time
            full = fetcher.fetch_long_text(mid)
            if full:
                text = full
            time.sleep(longtext_delay)

        posts.append({
            "mid": mid,
            "published_at": parse_date(raw_date),
            "author": user.get("screen_name", ""),
            "author_uid": str(user.get("id") or ""),
            "contents": clean_text(text),
        })
    return posts
