import asyncio
import random
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Playwright

from crawler.config import SiteConfig


class BrowserManager:
    def __init__(self, settings):
        self.settings = settings
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self.user_agents = [ua.strip() for ua in settings.user_agents.split(";")]
        self.headless = getattr(settings, "headless", True)

    def get_storage_state_path(self) -> Optional[str]:
        """Return path to a saved browser session (cookies) if it exists."""
        path = getattr(self.settings, "storage_state", None)
        if path and Path(path).exists():
            return path
        # Fallback: look for the conventional file next to the crawler
        for candidate in ("storage_state.json", "fb_storage_state.json"):
            if Path(candidate).exists():
                return candidate
        return None

    async def start(self):
        """Initialize playwright and browser."""
        self._playwright = await async_playwright().start()
        
        proxy = None
        if self.settings.crawler_proxy_url:
            proxy = {"server": self.settings.crawler_proxy_url}
        
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            proxy=proxy,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-web-security",
                "--disable-features=IsolateOrigins,site-per-process",
            ],
        )

    async def close(self):
        """Clean up browser resources."""
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    def get_random_user_agent(self) -> str:
        return random.choice(self.user_agents)

    @asynccontextmanager
    async def get_context(self, site_config: SiteConfig):
        """Create a new browser context with site-specific settings."""
        if not self._browser:
            await self.start()

        storage_state = self.get_storage_state_path()
        context_kwargs = dict(
            user_agent=self.get_random_user_agent(),
            viewport={"width": 1366, "height": 768},
            locale="vi-VN",
            timezone_id="Asia/Ho_Chi_Minh",
            extra_http_headers={
                "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
            java_script_enabled=True,
            bypass_csp=True,
        )
        # Reuse saved login session (FB) if available
        if storage_state:
            context_kwargs["storage_state"] = storage_state
            print(f"  🔑 Using saved browser session: {storage_state}")

        context = await self._browser.new_context(**context_kwargs)

        # Add stealth scripts
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.chrome = { runtime: {} };
            Object.defineProperty(navigator, 'permissions', {
                get: () => ({ query: () => Promise.resolve({ state: 'granted' }) })
            });
        """)

        # Set up request/response interception for anti-bot
        if site_config.anti_bot == "cloudflare":
            await context.route("**/*", lambda route: route.continue_())
        elif site_config.anti_bot == "recaptcha":
            pass  # Limited bypass

        try:
            yield context
        finally:
            await context.close()


class PageHelper:
    """Helper methods for page interactions."""
    
    @staticmethod
    async def wait_for_selector_safe(page, selector: str, timeout: int = 5000) -> bool:
        """Wait for selector, return False if not found."""
        try:
            await page.wait_for_selector(selector, timeout=timeout)
            return True
        except:
            return False

    @staticmethod
    async def extract_text(page, selector: str) -> Optional[str]:
        """Safely extract text from selector."""
        try:
            element = await page.query_selector(selector)
            if element:
                return (await element.inner_text()).strip()
        except:
            pass
        return None

    @staticmethod
    async def extract_attribute(page, selector: str, attr: str) -> Optional[str]:
        """Safely extract attribute from selector."""
        try:
            element = await page.query_selector(selector)
            if element:
                return await element.get_attribute(attr)
        except:
            pass
        return None

    @staticmethod
    async def extract_all_text(page, selector: str) -> list[str]:
        """Extract text from all matching elements."""
        try:
            elements = await page.query_selector_all(selector)
            return [(await el.inner_text()).strip() for el in elements if await el.inner_text()]
        except:
            return []

    @staticmethod
    async def extract_all_attributes(page, selector: str, attr: str) -> list[str]:
        """Extract attribute from all matching elements."""
        try:
            elements = await page.query_selector_all(selector)
            results = []
            for el in elements:
                val = await el.get_attribute(attr)
                if val:
                    results.append(val)
            return results
        except:
            return []

    @staticmethod
    async def scroll_to_bottom(page, steps: int = 3, delay: int = 1000):
        """Scroll page to trigger lazy loading."""
        for _ in range(steps):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(delay / 1000)

    @staticmethod
    async def click_if_exists(page, selector: str) -> bool:
        """Click element if it exists."""
        try:
            element = await page.query_selector(selector)
            if element and await element.is_visible():
                await element.click()
                return True
        except:
            pass
        return False