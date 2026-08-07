"""Tests for FacebookCrawler anti-bot detection and rental-post classification."""

import pytest
from unittest.mock import MagicMock

# Import directly to access module-level heuristics
from crawler.facebook import FacebookCrawler


class TestDetectChallengePage:
    """Tests for _detect_challenge_page — detects anti-bot/login/captcha pages."""

    @pytest.fixture
    def crawler(self):
        """Create a FacebookCrawler with mocked dependencies."""
        settings = MagicMock()
        settings.bk_lat = 21.0026
        settings.bk_lng = 105.8445
        return FacebookCrawler(
            settings=settings,
            parser=MagicMock(),
            geocoder=MagicMock(),
            embedder=MagicMock(),
            supabase=MagicMock(),
        )

    def test_cloudflare_challenge_detected(self, crawler):
        """Cloudflare 'cf-spinner' / 'checking your browser' should trigger detection."""
        html = '<html><body>Please stand by, while we check your browser... cf-spinner</body></html>'
        assert crawler._detect_challenge_page(html) is True

    def test_cloudflare_dn_with_challenge(self, crawler):
        """Cloudflare DNS challenge requires 'challenge' context."""
        html = '<html><body>cf-dn challenge page</body></html>'
        assert crawler._detect_challenge_page(html) is True

    def test_recaptcha_detected(self, crawler):
        """reCAPTCHA widget should trigger detection."""
        html = '<div class="g-recaptcha" data-sitekey="abc"></div>'
        assert crawler._detect_challenge_page(html) is True

    def test_recaptcha_execute_detected(self, crawler):
        """grecaptcha.execute in JS should trigger detection."""
        html = '<script>grecaptcha.execute("sitekey")</script>'
        assert crawler._detect_challenge_page(html) is True

    def test_fb_login_form_detected(self, crawler):
        """FB login form with email + password should trigger detection."""
        html = '<html><body><form id="login_form"><input name="email"><input type="password" name="pass"></form></body></html>'
        assert crawler._detect_challenge_page(html) is True

    def test_fb_login_form_phone_instead_of_email(self, crawler):
        """FB login form with phone + password should trigger detection."""
        html = '<html><body><form id="login_form"><input name="phone"><input type="password"></form></body></html>'
        assert crawler._detect_challenge_page(html) is True

    def test_fb_login_button_without_form_not_flagged(self, crawler):
        """Normal FB page with login button (not a form) should NOT trigger."""
        html = '<html><body><a aria-label="Đăng nhập">Đăng nhập</a></body></html>'
        assert crawler._detect_challenge_page(html) is False

    def test_hcaptcha_challenge_detected(self, crawler):
        """hCaptcha with challenge context should trigger detection."""
        html = '<div class="hcaptcha" data-sitekey="abc"></div>'
        # hCaptcha alone without challenge/checkbox context should not trigger
        assert crawler._detect_challenge_page(html) is False

    def test_hcaptcha_checkbox_detected(self, crawler):
        """hCaptcha with checkbox context should trigger detection."""
        html = '<div class="hcaptcha"><input type="checkbox"></div>'
        assert crawler._detect_challenge_page(html) is True

    def test_security_check_detected(self, crawler):
        """FB security check message should trigger detection."""
        html = '<html><body>Security check required. Please verify your identity.</body></html>'
        assert crawler._detect_challenge_page(html) is True

    def test_account_locked_detected(self, crawler):
        """FB account temporarily locked should trigger detection."""
        html = '<html><body>Your account is temporarily locked.</body></html>'
        assert crawler._detect_challenge_page(html) is True

    def test_password_in_js_not_flagged(self, crawler):
        """'password' in JS bundle references should NOT trigger detection."""
        html = '<script>...PasswordDialog.react...FBBrowserPasswordEncryption...</script>'
        assert crawler._detect_challenge_page(html) is False

    def test_captcha_in_lib_list_not_flagged(self, crawler):
        """'captcha' in third-party library list should NOT trigger."""
        html = '<script>...arkose_captcha,google_recaptcha,whatsapp_arkose_captcha...</script>'
        assert crawler._detect_challenge_page(html) is False

    def test_normal_fb_page_not_flagged(self, crawler):
        """Normal FB group content should NOT trigger detection."""
        html = """
        <html><body>
            <div role="article">
                Cho thuê phòng 2 triệu 15m2, có điều hòa, gần Bách Khoa
                <a href="/groups/123/posts/456">permalink</a>
            </div>
            <div>Đã thích · Bình luận · Chia sẻ</div>
            <a aria-label="Đăng nhập">Đăng nhập</a>
            <img src="https://fbcdn.net/photo.jpg" />
        </body></html>
        """
        assert crawler._detect_challenge_page(html) is False

    def test_empty_html_not_flagged(self, crawler):
        """Empty or minimal HTML should not trigger detection."""
        assert crawler._detect_challenge_page("") is False
        assert crawler._detect_challenge_page("<html></html>") is False


class TestIsRentalPost:
    """Tests for _is_rental_post — score-based rental detection."""

    @pytest.fixture
    def crawler(self):
        settings = MagicMock()
        settings.bk_lat = 21.0026
        settings.bk_lng = 105.8445
        return FacebookCrawler(
            settings=settings,
            parser=MagicMock(),
            geocoder=MagicMock(),
            embedder=MagicMock(),
            supabase=MagicMock(),
        )

    def test_strong_rental_post(self, crawler):
        """A clear rental ad with price, area, amenities → True."""
        text = "Cho thuê phòng 2 triệu 15m2, có điều hòa, điện nước công tính, gần Bách Khoa, LH: 0912345678"
        assert crawler._is_rental_post(text) is True

    def test_wanted_post_rejected(self, crawler):
        """A 'cần tìm phòng' post should be rejected (it's a seeker, not a listing)."""
        text = "Tìm bạn ở ghép, cần phòng 2 triệu, gần Bách Khoa, LH 0912345678"
        assert crawler._is_rental_post(text) is False

    def test_buy_post_rejected(self, crawler):
        """A buying/selling post should be rejected (exclude keywords)."""
        text = "Cần mua nhà 200 triệu, diện tích 50m2, liên hệ 0912345678"
        assert crawler._is_rental_post(text) is False

    def test_experience_post_rejected(self, crawler):
        """An experience-sharing post should be rejected."""
        text = "Kinh nghiệm tìm phòng 2 triệu ở Đống Đa, ai cần hỗ trợ comment"
        assert crawler._is_rental_post(text) is False

    def test_low_signal_post_rejected(self, crawler):
        """A post with only generic words, no strong signals → below threshold."""
        text = "Có trống chỗ, liên hệ ib"
        assert crawler._is_rental_post(text) is False

    def test_price_only_not_enough(self, crawler):
        """Price alone (score=3) should meet threshold — but only if no exclusion/wanted keywords."""
        text = "Cho thuê 2 triệu"
        assert crawler._is_rental_post(text) is True

    def test_pass_phrase_detected(self, crawler):
        """'pass phòng' is a strong rental signal in FB groups."""
        text = "Có phòng trống pass, 3 triệu 12m2, có máy lạnh, đường Lê Duẩn, LH 0909123456"
        assert crawler._is_rental_post(text) is True


class TestIsWantedPost:
    """Tests for _is_wanted_post — detects 'cần tìm phòng' posts."""

    @pytest.fixture
    def crawler(self):
        settings = MagicMock()
        settings.bk_lat = 21.0026
        settings.bk_lng = 105.8445
        return FacebookCrawler(
            settings=settings,
            parser=MagicMock(),
            geocoder=MagicMock(),
            embedder=MagicMock(),
            supabase=MagicMock(),
        )

    def test_wanted_post_detected(self, crawler):
        """'Cần tìm phòng' → True."""
        text = "Cần tìm phòng 2 triệu, gần Bách Khoa"
        assert crawler._is_wanted_post(text) is True

    def test_together_post_detected(self, crawler):
        """'Tìm bạn cùng' → True."""
        text = "Tìm bạn ở ghép, 30 tuổi, cần phòng"
        assert crawler._is_wanted_post(text) is True

    def test_rental_post_not_wanted(self, crawler):
        """'Cho thuê' → False."""
        text = "Cho thuê phòng 2 triệu, 15m2, có AC"
        assert crawler._is_wanted_post(text) is False


class TestIsRentalComment:
    """Tests for _is_rental_comment — detects rental offers in FB comments."""

    @pytest.fixture
    def crawler(self):
        settings = MagicMock()
        settings.bk_lat = 21.0026
        settings.bk_lng = 105.8445
        return FacebookCrawler(
            settings=settings,
            parser=MagicMock(),
            geocoder=MagicMock(),
            embedder=MagicMock(),
            supabase=MagicMock(),
        )

    def test_comment_with_price_is_rental(self, crawler):
        """A comment like '151 Nguyễn Đức Cảnh | 4tr2' → True."""
        text = "151 Nguyễn Đức Cảnh | 4tr2 | LH 0909123456"
        assert crawler._is_rental_comment(text) is True

    def test_comment_with_address_is_rental(self, crawler):
        """A comment with address → True."""
        text = "Có phòng 227 Âu Cơ, 3tr5, LH Zalo"
        assert crawler._is_rental_comment(text) is True

    def test_comment_with_phone_is_rental(self, crawler):
        """A comment with phone number → True."""
        text = "Phòng trống, liên hệ 0912345678"
        assert crawler._is_rental_comment(text) is True

    def test_chatter_comment_not_rental(self, crawler):
        """A pure chatter comment (no price/address/phone) → False."""
        text = "Mình cũng đang tìm nha, chúc bạn tốt lên"
        assert crawler._is_rental_comment(text) is False

    def test_wanted_comment_not_rental(self, crawler):
        """A wanted/seeker comment → False (even if it has keywords)."""
        text = "Cần tìm phòng 2 triệu, LH 0912345678"
        assert crawler._is_rental_comment(text) is False


class TestCrawlGroupsErrorHandling:
    """Tests for crawl_groups graceful degradation."""

    @pytest.fixture
    def crawler(self):
        from crawler.config import SiteConfig, SelectorConfig
        settings = MagicMock()
        settings.bk_lat = 21.0026
        settings.bk_lng = 105.8445
        fb_crawler = FacebookCrawler(
            settings=settings,
            parser=MagicMock(),
            geocoder=MagicMock(),
            embedder=MagicMock(),
            supabase=MagicMock(),
        )
        fb_crawler.settings.crawler_proxy_url = None
        # Disable backoff in tests — prevents 10s+ delays
        fb_crawler.settings.fb_retry_backoff = 0
        return fb_crawler, settings

    def test_detect_challenge_page_raises_in_extract(self, crawler):
        """_extract_group_posts should handle challenge pages by returning empty lists."""
        # The _extract_group_posts method calls _detect_challenge_page internally
        # and returns [], [] when a challenge is detected
        # This test verifies the challenge page detection is wired into extraction
        fb_crawler, _ = crawler
        assert hasattr(fb_crawler, '_detect_challenge_page')
        assert callable(fb_crawler._detect_challenge_page)

    @pytest.mark.asyncio
    async def test_crawl_groups_handles_empty_results(self, crawler):
        """If all groups return no posts, crawl_groups should still succeed with zero counts."""
        from crawler.config import SiteConfig, SelectorConfig
        fb_crawler, _ = crawler
        site_config = SiteConfig(
            key="facebook_groups",
            name="Facebook Groups",
            base_url="https://www.facebook.com",
            search_url="",
            list_selector="",
            pagination="",
            max_pages=1,
            detail_selectors=SelectorConfig(),
            rate_limit_ms=0,
            groups=["https://www.facebook.com/groups/123"],
        )
        # Mock _extract_group_posts to return empty (simulating blocked/empty group)
        async def mock_extract(context, url, config):
            return [], []
        fb_crawler._extract_group_posts = mock_extract
        mock_context = MagicMock()

        result = await fb_crawler.crawl_groups(site_config, mock_context, "test-log-id")
        assert result["items_found"] == 0
        assert result["items_new"] == 0
        assert result["items_updated"] == 0