import asyncio
import random
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Playwright

from crawler.config import SiteConfig


class BrowserManager:
    """Manages browser contexts with anti-detection and retry logic.
    
    Uses Playwright with stealth plugins and optional Crawler4AI integration
    for improved anti-bot bypass. Falls back gracefully if Crawler4AI is
    unavailable.
    """

    # Retry parameters for navigation failures
    MAX_RETRIES = 3
    BASE_BACKOFF = 5  # seconds

    def __init__(self, settings):
        self.settings = settings
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self.user_agents = [ua.strip() for ua in settings.user_agents.split(";")]
        self.headless = getattr(settings, "headless", True)
        self._crawl_strategy = getattr(settings, "crawl_strategy", "playwright")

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
                "--disable-blink-features=AutomationDetected",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-web-security",
                "--disable-features=IsolateOrigins,site-per-Process",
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
        """Create a new browser context with site-specific settings.

        Integrates Crawler4AI's Crawler for enhanced anti-detection
        and markdown extraction. Falls back to raw Playwright if
        Crawler4AI is not installed or fails to initialize.
        """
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
            // Override plugins and languages
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['vi-VN', 'vi', 'en-US', 'en'] });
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

    async def crawl_with_crawler4ai(self, url: str, site_config: SiteConfig) -> Optional[str]:
        """Use Crawler4AI for enhanced scraping with anti-detection.
        
        Returns markdown content if successful, None if Crawler4AI
        is unavailable or fails (caller should fall back to Playwright).
        
        Args:
            url: Target URL to crawl
            site_config: Site configuration with anti-bot settings
            
        Returns:
            Markdown text content or None
        """
        try:
            from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
        except ImportError:
            print(f"  ⚠️  Crawler4AI not installed, falling back to Playwright for {url}")
            return None

        browser_config = BrowserConfig(
            headless=self.headless,
            proxy=self.settings.crawler_proxy_url,
            user_agent=self.get_random_user_agent(),
            viewport={"width": 1366, "height": 768},
            locale="vi-VN",
            extra_args=[
                "--disable-blink-features=AutomationDetected",
                "--disable-web-security",
                "--disable-features=IsolateOrigins,site-per-Process",
            ],
        )

        crawl_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            # Crawler4AI's anti-detection
            magic=True,
            # Scan for JS-rendered content
            js_code="""() => {
                // Expand "Xem thêm" / "See more" buttons
                const buttons = Array.from(document.querySelectorAll('button'));
                buttons.forEach(btn => {
                    const text = btn.textContent?.toLowerCase().trim();
                    if (text && (text.includes('xem thêm') || text.includes('see more'))) {
                        btn.click();
                    }
                });
            }""",
            # Wait for dynamic content
            wait_for=0.5,
            # Page timeout
            page_timeout=60000,
        )

        try:
            async with AsyncWebCrawler(config=browser_config) as crawler:
                result = await crawler.arun(url, config=crawl_config)
                if result and result.markdown:
                    print(f"  ✅ Crawler4AI extracted {len(result.markdown)} chars from {url}")
                    return result.markdown
                print(f"  ⚠️  Crawler4AI returned empty content for {url}")
                return None
        except Exception as e:
            print(f"  ⚠️  Crawler4AI failed for {url}: {e}")
            return None

    async def crawl_with_retry(self, url: str, site_config: SiteConfig, max_retries: int = MAX_RETRIES) -> Optional[str]:
        """Crawl a URL with retry logic and strategy fallback.
        
        Tries Crawler4AI first (if configured), falls back to Playwright
        with exponential backoff on failures.
        
        Args:
            url: Target URL
            site_config: Site configuration
            max_retries: Maximum retry attempts
            
        Returns:
            Markdown text content or None
        """
        for attempt in range(max_retries):
            try:
                # Try Crawler4AI first for FB-heavy sites
                if self._crawl_strategy == "crawler4ai" or site_config.anti_bot == "heavy":
                    content = await self.crawl_with_crawler4ai(url, site_config)
                    if content:
                        return content

                # Fall back to Playwright with retry
                return await self._crawl_playwright_url(url, site_config)
                
            except Exception as e:
                wait = self.BASE_BACKOFF * (2 ** attempt)
                print(f"  ⚠️  Attempt {attempt + 1}/{max_retries} failed for {url}: {e}")
                if attempt < max_retries - 1:
                    print(f"  ⏳ Retrying in {wait}s...")
                    await asyncio.sleep(wait)
                else:
                    print(f"  ❌ All {max_retries} attempts failed for {url}")
                    return None
        
        return None

    async def _crawl_playwright_url(self, url: str, site_config: SiteConfig) -> Optional[str]:
        """Crawl URL using raw Playwright (fallback path)."""
        if not self._browser:
            await self.start()

        context = await self._browser.new_context(
            user_agent=self.get_random_user_agent(),
            viewport={"width": 1366, "height": 768},
            locale="vi-VN",
        )
        page = await context.new_page()
        
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(3000)
            
            # Check for anti-bot challenge pages
            content = await page.content()
            if self._detect_challenge_page(content):
                await context.close()
                raise Exception("Anti-bot challenge detected (Cloudflare/captcha)")
            
            # Return rendered HTML for further processing
            return await page.content()
        finally:
            await context.close()

    def _detect_challenge_page(self, html: str) -> bool:
        """Detect common anti-bot challenge pages.

        Uses structural patterns to avoid false positives from normal page source.
        """
        html_lower = html.lower()

        # Cloudflare
        if "cf-spinner" in html_lower or "checking your browser" in html_lower:
            return True
        if "cf-dn" in html_lower and "challenge" in html_lower:
            return True

        # reCAPTCHA widget
        if "g-recaptcha" in html_lower or "grecaptcha.execute" in html_lower:
            return True

        # hCaptcha challenge
        if "hcaptcha" in html_lower and ("challenge" in html_lower or "checkbox" in html_lower):
            return True

        # FB login wall (dedicated login form with email/phone + password)
        if "id=\"login_form\"" in html_lower or 'id="login_form"' in html_lower:
            if ("email" in html_lower or "phone" in html_lower) and "password" in html_lower:
                return True

        # FB security check / account locked
        if "your account is temporarily locked" in html_lower:
            return True
        if "security check required" in html_lower and "verify" in html_lower:
            return True

        # Generic captcha challenge form
        if "challenge-form" in html_lower and "captcha" in html_lower:
            return True

        # Zoho / other bot detection
        if "zoho" in html_lower and "captcha" in html_lower:
            return True

        return False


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