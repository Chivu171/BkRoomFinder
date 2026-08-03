"""Export a Facebook login session to storage_state.json for the crawler.

Usage (from apps/crawler):
    python scripts/export_fb_cookies.py

Opens a visible Chromium window. Log into Facebook in it. The script polls
the page every few seconds and auto-saves the session (cookies + localStorage)
to storage_state.json as soon as it detects you are logged in, then closes.

The crawler's BrowserManager loads storage_state.json automatically.
"""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

OUTPUT = Path(__file__).parent.parent / "storage_state.json"


async def is_logged_in(page) -> bool:
    """Best-effort check: not on a login/checkpoint page and has a feed cookie."""
    try:
        url = page.url
        if "login" in url or "checkpoint" in url or "two_factor" in url:
            return False
        # A logged-in session normally has these cookies set
        cookies = await page.context.cookies("https://www.facebook.com")
        names = {c["name"] for c in cookies}
        if "c_user" in names or "sb" in names:
            return True
    except Exception:
        return False
    return False


async def main():
    print(f"Opening browser at facebook.com — log in, then wait. Session will be saved to {OUTPUT}")

    pw = await async_playwright().start()
    browser = await pw.chromium.launch(
        headless=False,
        args=["--disable-blink-features=AutomationControlled"],
    )
    context = await browser.new_context(
        locale="vi-VN",
        timezone_id="Asia/Ho_Chi_Minh",
        extra_http_headers={
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        },
    )
    page = await context.new_page()
    await page.goto("https://www.facebook.com/login", wait_until="domcontentloaded", timeout=60000)
    print("If you are already logged in on another tab, you may just open facebook.com.")
    print("Waiting for login... (polling every 5s, timeout 5 min)")

    saved = False
    try:
        for _ in range(60):
            await page.wait_for_timeout(5000)
            if await is_logged_in(page):
                state = await context.storage_state(path=str(OUTPUT))
                n_cookies = len(state.get("cookies", []))
                print(f"\n✓ Logged in. Saved session to {OUTPUT} ({n_cookies} cookies)")
                saved = True
                break
            print(f"  ... still waiting (url={page.url[:60]})")
        if not saved:
            print("Timeout. Session not saved — re-run and log in again.")
    finally:
        await browser.close()
        await pw.stop()


if __name__ == "__main__":
    asyncio.run(main())
