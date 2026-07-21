import time, urllib.parse, json
from typing import Optional

import curl_cffi.requests as curl_req

SEARCH_URL = "https://m.weibo.cn/api/container/getIndex"
HEADERS_TEMPLATE = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/110.0.0.0 Mobile Safari/537.36",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://m.weibo.cn/",
}


class WeiboFetcher:
    def __init__(self, cookies: dict):
        self._session = curl_req.Session()
        for k, v in cookies.items():
            self._session.cookies.set(k, v)

    def search_page(self, keyword: str, page: int = 1, search_type: int = 1) -> Optional[dict]:
        kw_enc = urllib.parse.quote(keyword)
        params = f"100103type%3D{search_type}%26q%3D{kw_enc}"
        url = f"{SEARCH_URL}?containerid={params}&page={page}"
        try:
            r = self._session.get(url, headers=HEADERS_TEMPLATE, impersonate="chrome110", timeout=20)
        except Exception as e:
            return {"ok": 0, "error": str(e)}

        if r.status_code != 200:
            return {"ok": 0, "error": f"HTTP {r.status_code}"}

        body = r.text
        if "Sina Visitor System" in body or "passport.weibo.cn" in body:
            return {"ok": 0, "error": "visitor_system"}

        try:
            return r.json()
        except json.JSONDecodeError:
            return {"ok": 0, "error": "invalid_json", "raw": body[:500]}

    def fetch_long_text(self, mid: str) -> Optional[str]:
        url = f"https://m.weibo.cn/statuses/extend?id={mid}"
        try:
            r = self._session.get(url, headers=HEADERS_TEMPLATE, impersonate="chrome110", timeout=20)
            if r.status_code != 200:
                return None
            j = r.json()
            if j.get("ok") == 1:
                return j.get("data", {}).get("longTextContent")
        except Exception:
            pass
        return None

    def search_all(self, keyword: str, max_pages: int = 30, delay: float = 2.5, search_type: int = 1):
        for page in range(1, max_pages + 1):
            if page > 1:
                time.sleep(delay)
            result = self.search_page(keyword, page, search_type=search_type)
            yield result
            if result.get("ok") != 1:
                break
            cards = result.get("data", {}).get("cards", [])
            if not cards or len(cards) == 0:
                break
