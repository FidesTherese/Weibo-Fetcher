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


def parse_page(json_data: dict) -> list[dict]:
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
        posts.append({
            "mid": str(mblog.get("mid") or mblog.get("id") or ""),
            "published_at": parse_date(raw_date),
            "author": user.get("screen_name", ""),
            "author_uid": str(user.get("id") or ""),
            "contents": clean_text(mblog.get("text", "")),
        })
    return posts
