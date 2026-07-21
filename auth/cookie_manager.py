import json, pathlib
from typing import Optional

COOKIE_FILE = pathlib.Path(__file__).resolve().parent.parent / "visitor_cookies.json"

def get_cached() -> Optional[dict]:
    if COOKIE_FILE.exists():
        return json.loads(COOKIE_FILE.read_text(encoding="utf-8"))
    return None

def save_cookies(cookies: dict):
    COOKIE_FILE.write_text(json.dumps(cookies, ensure_ascii=False, indent=2), encoding="utf-8")

def fetch_fresh() -> dict:
    import asyncio
    from playwright.async_api import async_playwright

    async def _run():
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            ctx = await browser.new_context(
                user_agent="Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 "
                           "(KHTML, like Gecko) Chrome/110.0.0.0 Mobile Safari/537.36"
            )
            page = await ctx.new_page()
            await page.goto("https://m.weibo.cn", wait_until="networkidle", timeout=30000)
            await page.wait_for_timeout(3000)
            raw = await ctx.cookies()
            await browser.close()
            return {c["name"]: c["value"] for c in raw}

    return asyncio.run(_run())

def ensure_cookies() -> dict:
    cached = get_cached()
    if cached:
        return cached
    fresh = fetch_fresh()
    save_cookies(fresh)
    return fresh

def refresh() -> dict:
    fresh = fetch_fresh()
    save_cookies(fresh)
    return fresh
