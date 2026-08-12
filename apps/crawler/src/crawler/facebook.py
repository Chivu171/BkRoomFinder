import asyncio
import hashlib
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Optional
from playwright.async_api import Page
from crawler.extractor import ExtractedListing
from crawler.config import SiteConfig


# Keywords suggesting a post is actually about renting a room
RENTAL_KEYWORDS = [
    "cho thuê", "cho thue", "phòng", "phong tro", "nhà trọ", "nha tro", "pass phòng",
    "pass trọ", "gửi phòng", "cần sang", "tìm người ở ghép", "ở ghép", "ở ghép",
    "điều hòa", "khép kín", "giá", "triệu", "m2", "m²", "địa chỉ",
]

# Amenity words that strongly signal a room-for-rent ad even without "phòng"
AMENITY_KEYWORDS = [
    "điều hòa", "máy lạnh", "máy giặt", "thang máy", "nội thất", "camera",
    "để xe", "gửi xe", "bếp", "wifi", "nóng lạnh", "tủ lạnh", "ban công",
    "khép kín", "full nội thất", "wc riêng", "vệ sinh riêng",
]

# Location signals: address/distance/BK keywords (used with amenity to accept)
LOCATION_KEYWORDS = [
    "bách", "bách khoa", "phố", "đường", "ngõ", "ngách", "quận", "km",
    "hà nội", "ha noi", "đền lừ", "giải phóng",
]

# Keywords strongly indicating NOT a rental post
EXCLUDE_KEYWORDS = [
    "xin tư vấn", "nhờ tư vấn", "nên chọn", "không nên", "cảnh báo",
    "lừa đảo", "kinh nghiệm", "mẹo", "review", "bán", "cần mua", "rao vặt",
]

# Strong signals: post is clearly a room-for-rent ad (owner/renter offering)
STRONG_RENTAL_SIGNALS = [
    "cho thuê", "cho thue", "pass phòng", "pass trọ", "cần sang", "gửi phòng",
    "chuyển nhượng", "sang lại", "nhà trọ", "phòng trọ", "phòng cho thuê",
    "cho thuê lại", "sublease", "cần pass", "sang trọ",
    "khai trương", "trống phòng", "mới bong", "phòng mới", "nhận phòng",
    "còn phòng", "cho thuê gấp", "phòng đẹp", "full nội thất", "ở luôn",
]

# Negative signals: post is someone LOOKING for a room, not renting one out
WANTED_POST_SIGNALS = [
    "tìm b cùng", "tìm bạn cùng", "tìm bạn ở ghép", "mình cần phòng", "tôi cần phòng",
    "cần tìm phòng", "tìm phòng", "muốn thuê", "cần thuê", "đi tìm", "tìm bạn ghép",
    "tìm bạn ở", "cần bạn ở ghép", "ai có phòng", "bạn nào có phòng", "nhờ tư vấn",
    "xin tư vấn", "nên chọn", "nên thuê", "mọi người cho hỏi", "cho mình hỏi",
    "các bạn cho hỏi", "em hỏi", "hỏi giá", "giá bao nhiêu", "có phòng nào",
    # Same intent, different phrasing — landlords reply to all of these, so
    # missing any one loses room offers (e.g. "kiếm phòng" == "cần tìm phòng").
    "kiếm phòng", "kiếm trọ", "tìm trọ", "cần trọ", "tìm phòng trọ",
    "kiếm phòng trọ", "tìm chỗ ở", "kiếm chỗ ở", "cần chỗ ở", "ghép phòng",
    "tìm ở ghép", "cần ở ghép", "xin ở ghép",
]

# Signals that the poster is a broker/owner offering (vs student searching)
SELLER_SIGNALS = [
    "liên hệ em", "lh em", "lh sđt", "liên hệ số", "gọi điện", "call", "liên hệ zalo",
    "nhắn zalo", "anh chị quan tâm", "ai quan tâm", "ib", "inbox", "địa chỉ",
    "có sẵn", "nhận phòng", "vào ở ngay", "xem phòng", "xem nhà", "đi xem",
]

# Scoring weights for the rental-detection heuristic
SCORE = {
    "strong_rental": 3,    # "cho thuê / pass phòng / cần sang" etc.
    "price": 3,            # "2,5 triệu", "3tr", "4tr5"
    "area": 2,             # "15m2", "20 m²"
    "seller": 2,           # phone / "liên hệ em" / "ib" — poster is the renter
    "amenity": 1,          # "điều hòa", "wifi", ...
    "location": 1,         # "gần BK", "ngõ X", "quận Y"
    "room_word": 1,        # "phòng", "nhà trọ", "phòng trọ"
}
RENTAL_THRESHOLD = 3


class FacebookCrawler:
    """Crawl Facebook Groups without login (headless). Filters to rental posts."""

    def __init__(self, settings, parser, geocoder, embedder, supabase):
        self.settings = settings
        self.parser = parser
        self.geocoder = geocoder
        self.embedder = embedder
        self.supabase = supabase

    async def crawl_groups(self, site_config: SiteConfig, context, crawl_log_id: str) -> dict:
        """Crawl all configured FB groups with retry and graceful degradation.
        
        If a group is blocked (captcha/login/anti-bot), skips it and continues
        with remaining groups. Web sources remain unaffected.
        """
        groups = site_config.groups or []
        items_found = 0
        items_new = 0
        items_updated = 0
        errors = []
        groups_blocked = 0

        # Retry config for group-level failures (anti-bot challenges)
        max_retries = 3
        # Configurable backoff base (seconds); 0 = no retry delay (useful for tests)
        base_backoff = getattr(self.settings, "fb_retry_backoff", 10)

        for group_url in groups:
            group_success = False
            for attempt in range(max_retries):
                try:
                    posts, wanted_posts = await self._extract_group_posts(context, group_url, site_config)
                    
                    print(f"  📘 Group: {group_url} — Found {len(posts)} posts, {len(wanted_posts)} wanted")

                    # Wanted posts ("cần tìm phòng") attract landlords posting room offers in
                    # the comments — open each one and harvest those offers as listings.
                    if wanted_posts:
                        print(f"    💬 Scanning comments under {len(wanted_posts)} wanted posts...")
                        comment_posts = await self._extract_wanted_post_comments(
                            context, wanted_posts, site_config
                        )
                        print(f"    💬 Found {len(comment_posts)} rental offers in comments")
                        posts = posts + comment_posts

                    for post in posts:
                        items_found += 1
                        try:
                            result = await self._process_post(post, site_config, crawl_log_id)
                            if result == "new":
                                items_new += 1
                            elif result == "updated":
                                items_updated += 1
                        except Exception as e:
                            errors.append(f"{group_url}: {str(e)}")
                            print(f"    ❌ Error processing post: {e}")

                    group_success = True
                    break

                except Exception as e:
                    error_msg = str(e)
                    print(f"  📘 Group: {group_url} (attempt {attempt + 1}/{max_retries}) ❌ {error_msg}")
                    errors.append(f"{group_url}: {error_msg}")
                    
                    if attempt < max_retries - 1 and base_backoff > 0:
                        backoff = base_backoff * (2 ** attempt)
                        print(f"    ⏳ Retrying in {backoff}s...")
                        await asyncio.sleep(backoff)
                    else:
                        groups_blocked += 1
                        if base_backoff > 0:
                            errors.append(f"{group_url}: failed after {max_retries} attempts")

            await asyncio.sleep(site_config.rate_limit_ms / 1000)

        if groups_blocked:
            print(f"  ⚠️  {groups_blocked} group(s) blocked — continuing with web sources")

        return {
            "items_found": items_found,
            "items_new": items_new,
            "items_updated": items_updated,
            "errors": errors,
            "groups_blocked": groups_blocked,
        }

    async def _extract_group_posts(self, context, group_url: str, site_config: SiteConfig) -> tuple[list[dict], list[dict]]:
        """Extract top-level posts from a group page (filtering out comments).

        Uses infinite scroll + "sort by recent" to surface more posts, expands
        truncated ("Xem thêm") posts so price/address are not lost.

        Returns (rental_posts, wanted_posts) — wanted posts ("cần tìm phòng")
        are kept separately because landlords often reply to them with room offers.
        """
        page = await context.new_page()
        posts = []
        wanted_posts = []
        try:
            # Sort by most recent so newly-posted rentals appear first
            base_url = group_url.split("?")[0]
            recent_url = base_url + "?sorting_setting=RECENT_POSTS"
            await page.goto(recent_url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(6000)

            seen_permalinks = set()
            raw_articles = {}
            stale_scrolls = 0
            last_article_count = 0

            for _ in range(10):
                # Scroll to trigger lazy loading (End key works better than scrollTo on FB)
                await page.keyboard.press("End")
                await page.wait_for_timeout(2500)

                articles = page.locator("div[role='article']")
                count = await articles.count()
                if count <= last_article_count:
                    stale_scrolls += 1
                    # Keep going a bit in case FB loads slowly, then give up
                    if stale_scrolls >= 3:
                        break
                else:
                    stale_scrolls = 0
                last_article_count = count

                # Only check for challenge pages if NO articles found after scrolling.
                # FB embeds hidden login forms in DOM even when logged in — checking
                # before seeing articles causes false positives.
                if count == 0 and stale_scrolls >= 2:
                    html = await page.content()
                    if self._detect_challenge_page(html):
                        print(f"    ⚠️  Anti-bot challenge detected on {group_url}")
                        await page.close()
                        return [], []  # Graceful degradation: skip this group

                for i in range(count):
                    try:
                        el = articles.nth(i)
                        text = await el.inner_text(timeout=3000)
                        if not text.strip():
                            continue

                        # Expand long posts — FB UI may be VN ("Xem thêm") or EN ("See more")
                        for btn_label in ("Xem thêm", "See more"):
                            try:
                                more_btn = el.get_by_text(btn_label, exact=False).first
                                if await more_btn.is_visible(timeout=800):
                                    await more_btn.click()
                                    await page.wait_for_timeout(1000)
                                    text = await el.inner_text(timeout=3000)
                                    break
                            except:
                                pass

                        # Get permalink (post or comment)
                        links = await el.locator("a[href*='/groups/']").evaluate_all(
                            "els => els.map(e => e.href)"
                        )
                        permalink = None
                        for href in links:
                            if "/posts/" in href or "?story_fbid=" in href:
                                permalink = href.split("&__cft__")[0].split("&__tn__")[0]
                                break

                        # Dedupe by permalink; group header re-appears in every article's
                        # scope, so only collect each unique article once
                        dedupe_key = permalink or text.strip()[:80]
                        if dedupe_key in seen_permalinks:
                            continue
                        seen_permalinks.add(dedupe_key)

                        raw_articles[dedupe_key] = {
                            "el": el,
                            "text": text,
                            "permalink": permalink,
                        }
                    except Exception:
                        continue

            # Count image frequency across ALL articles: a photo that shows up in many
            # articles is shared group content (cover/logo), not a post's own photo.
            freq = {}
            for item in raw_articles.values():
                item["images"] = await self._collect_article_images(item["el"])
                for url in item["images"]:
                    freq[url] = freq.get(url, 0) + 1

            # Second pass: build the final post list, keeping only photos that belong
            # to exactly one article (real post photos).
            for item in raw_articles.values():
                try:
                    text = item["text"]
                    permalink = item["permalink"]

                    # Strip comments *within* this article (for top-level posts, keep
                    # only post content; standalone rental comments become their own items)
                    clean_text = self._clean_post_text(text)

                    # Only keep rental posts/comments
                    if not self._is_rental_post(clean_text):
                        # Not a rental ad — but if it's a "wanted/tìm phòng" post, keep it
                        # so we can later harvest room offers from its comments.
                        if permalink and self._is_wanted_post(clean_text):
                            wanted_posts.append({
                                "permalink": permalink,
                                "text": clean_text,
                            })
                        continue

                    images = [url for url in item["images"] if freq.get(url, 0) == 1]

                    author = self._extract_author(text)
                    is_comment = "comment_id=" in (permalink or "")
                    posts.append({
                        "permalink": permalink,
                        "author": author,
                        "text": clean_text,
                        "is_comment": is_comment,
                        "images": images[:8],
                    })
                except Exception:
                    continue
        finally:
            await page.close()

        return posts, wanted_posts

    async def _collect_article_images(self, article) -> list[str]:
        """Collect photo URLs from an FB article (raw, before frequency filtering).

        FB lazy-loads images, so scroll each one into view first, then read
        src/currentSrc. Only keeps images inside a photo link (real post photos),
        filters out avatars (small) and UI/emoji assets.
        """
        try:
            imgs = article.locator("img")
            count = await imgs.count()
            urls = []
            for i in range(min(count, 12)):
                try:
                    img = imgs.nth(i)
                    await img.scroll_into_view_if_needed(timeout=1500)
                    await img.evaluate("el => el.complete || (el.src = el.src)")
                    src = await img.get_attribute("src") or await img.get_attribute("currentSrc") or ""
                    if not src or "fbcdn.net" not in src or "static" in src or "emoji" in src:
                        continue
                    # Only actual post photos live inside a photo anchor link
                    parent_href = await img.evaluate(
                        "el => { const a = el.closest('a'); return a ? (a.href || '') : ''; }"
                    )
                    if "/photo" not in parent_href and "fbid=" not in parent_href:
                        continue
                    # Small images are avatars/thumbnails, skip them
                    box = await img.bounding_box()
                    if box and (box["width"] < 80 or box["height"] < 80):
                        continue
                    # Keep the FULL URL — FB CDN serves images via signed query
                    # params (oh/oe/_nc_*); stripping them causes HTTP 403.
                    if src and src not in urls:
                        urls.append(src)
                except Exception:
                    continue
            return urls[:8]
        except Exception:
            return []

    def _is_rental_post(self, text: str) -> bool:
        """Score-based detection: is this a room-for-rent ad (vs a roommate-seeking post)?"""
        t = text.lower()

        # Hard exclusions
        for kw in EXCLUDE_KEYWORDS:
            if kw in t:
                return False

        # Someone looking FOR a room (roommate/wanted) is not a listing
        for kw in WANTED_POST_SIGNALS:
            if kw in t:
                return False

        score = 0
        # Strong rental verb/ad phrasing
        if any(kw in t for kw in STRONG_RENTAL_SIGNALS):
            score += SCORE["strong_rental"]
        # Price present
        if re.search(r"\d+[.,]?\d*\s*(tr|triệu|trieu|k)\b", t, re.IGNORECASE):
            score += SCORE["price"]
        # Area present
        if re.search(r"\d+\s*(m\s*2|m2|m²|vuông)", t, re.IGNORECASE):
            score += SCORE["area"]
        # Seller signals (phone, "liên hệ em", "ib", ...)
        if re.search(r"(0[3|5|7|8|9]\d{8,9})", t) or any(kw in t for kw in SELLER_SIGNALS):
            score += SCORE["seller"]
        # Amenities
        if any(kw in t for kw in AMENITY_KEYWORDS):
            score += SCORE["amenity"]
        # Location
        if any(kw in t for kw in LOCATION_KEYWORDS):
            score += SCORE["location"]
        # Room vocabulary
        if any(kw in t for kw in ("phòng", "nhà trọ", "nha tro", "phong tro")):
            score += SCORE["room_word"]

        return score >= RENTAL_THRESHOLD

    def _is_wanted_post(self, text: str) -> bool:
        """True if this is a 'cần tìm phòng' post (someone LOOKING for a room)."""
        t = text.lower()
        return any(kw in t for kw in WANTED_POST_SIGNALS)

    def _detect_challenge_page(self, html: str) -> bool:
        """Detect FB anti-bot / login / captcha challenge pages.

        Uses structural patterns (not just keywords) to avoid false positives
        from normal FB page source containing words like 'password' in JS bundles.
        Returns True only if a real challenge page is detected.
        """
        html_lower = html.lower()

        # Cloudflare: specific class names + check-your-browser text
        if "cf-spinner" in html_lower or "checking your browser" in html_lower:
            return True
        if "cf-dn" in html_lower and "challenge" in html_lower:
            return True

        # reCAPTCHA: actual widget element (not just library references)
        if "g-recaptcha" in html_lower or "grecaptcha.execute" in html_lower:
            return True

        # hCaptcha: actual challenge form
        if "hcaptcha" in html_lower and ("challenge" in html_lower or "checkbox" in html_lower):
            return True

        # FB login wall: full-page redirect with email/phone input + password field
        # Distinguish from normal FB header login by checking for a dedicated login form
        if "id=\"login_form\"" in html_lower or 'id="login_form"' in html_lower:
            # Verify it's actually a login challenge (has email + password inputs)
            if ("email" in html_lower or "phone" in html_lower) and "password" in html_lower:
                return True

        # FB security check / account locked: specific messages
        if "your account is temporarily locked" in html_lower:
            return True
        if "security check required" in html_lower and "verify" in html_lower:
            return True

        # Generic captcha challenge form
        if "challenge-form" in html_lower and "captcha" in html_lower:
            return True

        # Zoho / other bot detection services
        if "zoho" in html_lower and "captcha" in html_lower:
            return True

        return False

    def _is_rental_comment(self, text: str) -> bool:
        """Is this comment a room offer (vs chatter)?

        Comments under wanted posts are terse ("151 Nguyễn Đức Cảnh | 4tr2"), so the
        strict ≥3-point heuristic is too aggressive. Instead, any comment whose regex
        extraction yields a price, an address, or a phone is treated as an offer —
        unless it's itself a wanted/chatter message.
        """
        if self._is_wanted_post(text):
            return False
        ex = self._regex_extract({"text": text, "author": None})
        return ex.price_vnd is not None or ex.address is not None or bool(ex.phones)

    async def _extract_wanted_post_comments(self, context, wanted_posts, site_config) -> list[dict]:
        """Open wanted posts and harvest rental offers from their comments.

        Landlords commonly reply to "cần tìm phòng" posts with their own room ads
        (price, phone, address). Each such comment becomes its own listing.

        Runs post harvesting concurrently (bounded by ``fb_harvest_parallel``),
        caps total work via ``fb_harvest_budget_sec``, and dedupes offers across
        posts so one landlord pasting the same ad into several wanted posts
        yields a single listing (while different rooms from the same phone stay
        separate).
        """
        max_posts = getattr(self.settings, "fb_max_wanted_posts", 30)
        max_offers = getattr(self.settings, "fb_max_offers_per_post", 40)
        parallel = getattr(self.settings, "fb_harvest_parallel", 3)
        budget_sec = getattr(self.settings, "fb_harvest_budget_sec", 600)
        deadline = time.monotonic() + budget_sec

        posts = []
        seen_posts = set()
        for wp in wanted_posts:
            permalink = wp.get("permalink")
            if not permalink or permalink in seen_posts:
                continue
            seen_posts.add(permalink)
            posts.append(wp)
            if len(posts) >= max_posts:
                break

        sem = asyncio.Semaphore(parallel)

        async def harvest_one(wp: dict) -> list[dict]:
            async with sem:
                if time.monotonic() > deadline:
                    return []
                try:
                    offers = await self._harvest_post_comments(
                        context, wp, site_config, max_offers, deadline
                    )
                except Exception as e:
                    print(f"    ⚠️  Comment harvest failed for {wp.get('permalink')}: {e}")
                    return []
                await asyncio.sleep(site_config.rate_limit_ms / 1000)
                return offers

        batches = await asyncio.gather(*[harvest_one(wp) for wp in posts])

        # Global dedup: same ad (phone + fingerprint) pasted into several posts → 1 listing.
        results = []
        seen_offers = set()
        for offers in batches:
            for offer in offers:
                key = self._offer_key(offer)
                if key in seen_offers:
                    continue
                seen_offers.add(key)
                results.append(offer)

        return results

    async def _harvest_post_comments(
        self, context, wp: dict, site_config, max_offers: int, deadline: float
    ) -> list[dict]:
        """Open one wanted post and collect rental-offer comments from it."""
        permalink = wp["permalink"]
        offers = []
        page = await context.new_page()
        try:
            await page.goto(permalink, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(5000)

            # Expand + scroll to load comment threads (VN & EN labels)
            for _ in range(8):
                for label in ("Xem thêm bình luận", "See more comments",
                              "Xem thêm câu trả lời", "See more replies",
                              "Xem thêm", "See more"):
                    try:
                        btn = page.get_by_text(label, exact=False).first
                        if await btn.is_visible(timeout=500):
                            await btn.click()
                            await page.wait_for_timeout(800)
                            break
                    except Exception:
                        continue
                await page.keyboard.press("End")
                await page.wait_for_timeout(1200)
                if time.monotonic() > deadline:
                    break

            # Collect top-level rental offers from comments
            articles = page.locator("div[role='article']")
            count = await articles.count()
            for i in range(count):
                if len(offers) >= max_offers:
                    break
                if time.monotonic() > deadline:
                    break
                try:
                    el = articles.nth(i)
                    text = await el.inner_text(timeout=2000)
                    if not text.strip():
                        continue
                    clean = self._clean_post_text(text)
                    # A comment offering a room has price/address/phone (regex
                    # catchable) — the parent wanted post itself fails this check.
                    if not self._is_rental_comment(clean):
                        continue
                    comment_permalink = await self._extract_comment_permalink(el)
                    if not comment_permalink:
                        continue
                    offers.append({
                        "permalink": comment_permalink,
                        "author": self._extract_author(text),
                        "text": clean,
                        "is_comment": True,
                        "images": await self._collect_article_images(el),
                        "harvested_comment": True,
                    })
                except Exception:
                    continue
        finally:
            await page.close()

        return offers

    async def _extract_comment_permalink(self, article) -> Optional[str]:
        """Return a stable permalink for a comment article, with fallbacks.

        Prefers a real ``comment_id`` link; falls back to reply/story links; and
        finally to a text-based synthetic key so cross-run dedupe still works.
        """
        links = await article.locator("a[href*='/groups/']").evaluate_all(
            "els => els.map(e => e.href)"
        )
        cleaned = [h.split("&__cft__")[0].split("&__tn__")[0] for h in links]
        for h in cleaned:
            if "comment_id=" in h:
                return h
        for h in cleaned:
            if "reply_comment_id=" in h or "story_fbid=" in h:
                return h
        try:
            text = await article.inner_text(timeout=2000)
            digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]
            return f"facebook://comment/{digest}"
        except Exception:
            return None

    def _offer_fingerprint(self, text: str) -> str:
        """Normalized text for dedupe: lowercase, phone numbers removed, spaces collapsed.

        Price/area/address are preserved — they describe the room itself, so the
        same phone with different room details yields different fingerprints.
        """
        t = (text or "").lower()
        t = re.sub(r"0[3|5|7|8|9]\d{8,9}", " ", t)
        return re.sub(r"\s+", " ", t).strip()

    def _offer_key(self, offer: dict) -> tuple:
        """Dedupe key for an offer.

        With a phone → (phone, fingerprint): the same landlord pasting the same
        ad into several posts is one listing, but two DIFFERENT rooms from the
        same phone stay separate. Without a phone → (permalink) — comment-level
        dedupe only.
        """
        text = offer.get("text", "")
        phones = re.findall(r"0[3|5|7|8|9]\d{8,9}", text)
        if phones:
            return ("phone", phones[0], self._offer_fingerprint(text))
        return ("permalink", offer.get("permalink") or text)

    def _extract_author(self, text: str) -> Optional[str]:
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if lines and "|" not in lines[0] and len(lines[0]) < 60:
            return lines[0]
        return None

    def _clean_post_text(self, text: str) -> str:
        """Remove FB chrome (reaction counts, buttons, timestamps, comments)."""
        # Comments start after the reaction bar. Keep only the post content.
        for marker in ["Tất cả cảm xúc", "Tất cả:"]:
            idx = text.find(marker)
            if idx > 0:
                text = text[:idx]
                break

        lines = [l.strip() for l in text.split("\n") if l.strip()]
        cleaned = []
        for line in lines:
            # Skip reaction counts, buttons, and time-ago markers (both VN + EN forms:
            # "5 giờ", "21m", "2h", "Just now", "Vừa xong", "8s", "1 phút", "3 ngày")
            if re.match(
                r"^(?:\d+|Tất cả cảm xúc|Thích|Bình luận|Chia sẻ|Xem thêm bình luận)$", line
            ) or re.match(
                r"^(\d+\s*(giờ|phút|ngày|h|m|s)\b|vừa xong|just now|now|.*\s+(giờ|phút|ngày))$",
                line,
                re.IGNORECASE,
            ):
                continue
            cleaned.append(line)
        return "\n".join(cleaned)

    async def _process_post(self, post: dict, site_config: SiteConfig, crawl_log_id: str) -> str:
        """Parse a single FB post into a listing and upsert."""
        text = post["text"]
        permalink = post["permalink"]
        source_url = permalink or f"facebook://{post['author']}/{post['text'][:40]}"

        # Save raw post text
        try:
            await self.supabase.save_raw_listing({
                "source_url": source_url,
                "source_name": "facebook_groups",
                "raw_html": text,
                "crawl_log_id": crawl_log_id,
            })
        except Exception:
            pass  # raw save failure shouldn't block listing

        # Regex quick-extract first
        extracted = self._regex_extract(post)
        extracted.images = post.get("images") or []

        # Comments harvested from wanted posts: run AI only when a phone is present
        # but the address is missing (the weak spot of regex on terse comments) —
        # avoids burning OpenRouter tokens on comments that are already complete.
        if post.get("harvested_comment"):
            needs_ai = bool(extracted.phones) and extracted.address is None
        else:
            needs_ai = extracted.price_vnd is None or extracted.address is None or extracted.area_m2 is None
        if needs_ai:
            print(f"    🤖 Using AI parser for FB post (missing fields)")
            ai_extracted = await self.parser.parse_fb_post(post)
            extracted = self._merge(extracted, ai_extracted)

        # price_vnd is nullable now — keep posts with an address even without a price.
        # Skip only when neither price nor address is available (nothing to show).
        if extracted.address is None:
            if extracted.price_vnd is None:
                print(f"    ⏭️  Skipping post — no address and no price extracted")
                return "skipped"
            print(f"    ⏭️  Skipping post — no address extracted")
            return "skipped"

        # Geocode
        if extracted.address and not (extracted.lat and extracted.lng):
            print(f"    📍 Geocoding: {extracted.address[:80]}...")
            lat, lng = await self.geocoder.geocode(extracted.address)
            if lat and lng:
                extracted.lat = lat
                extracted.lng = lng

        if extracted.lat and extracted.lng:
            extracted.distance_to_bk_m = int(self.geocoder.haversine_distance(
                extracted.lat, extracted.lng,
                self.settings.bk_lat, self.settings.bk_lng
            ))

        # Embedding
        embedding = await self.embedder.embed(extracted)

        listing_data = extracted.to_db_dict()
        listing_data["embedding"] = embedding
        listing_data["source_url"] = source_url
        listing_data["source_name"] = "facebook_groups"
        now = datetime.now(timezone.utc).isoformat()
        listing_data["crawled_at"] = now
        listing_data["expires_at"] = (datetime.now(timezone.utc) + timedelta(hours=36)).isoformat()

        existing = await self.supabase.get_listing_by_url(source_url)
        if existing:
            await self.supabase.update_listing(existing["id"], listing_data)
            return "updated"
        else:
            await self.supabase.insert_listing(listing_data)
            return "new"

    def _regex_extract(self, post: dict) -> ExtractedListing:
        """Quick regex extraction from FB post text."""
        text = post["text"]
        result = ExtractedListing(
            host_name=post.get("author"),
            description=text,
            confidence=0.5,
        )

        # Title = first meaningful line, skipping author name and short junk
        # (e.g. stray "Just now"/"21m" that survived cleaning).
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        author = post.get("author")
        candidates = [l for l in lines if l != author and len(l) >= 6]
        first_line = (candidates[0] if candidates else (lines[0] if lines else text))[:120]
        result.title = first_line

        # Price — handles: "2.400.000đ", "2,5 triệu", "3tr", "4tr5" (=4.5tr),
        # "1tr8", "2.5tr", "1500k". Order matters: try explicit-format first so
        # "Điện 3.8k/số" is never mistaken for the room price.
        m = re.search(r"(\d[\d.,]*)\s*(?:đ|vnd|đồng)\b", text, re.IGNORECASE)
        if m:
            result.price_vnd = int(m.group(1).replace(".", "").replace(",", ""))
        elif m := re.search(r"(\d+)[.,]?(\d*)\s*(?:triệu|trieu|tr)\b", text, re.IGNORECASE):
            whole = int(m.group(1))
            frac = m.group(2)
            val = whole + float(f"0.{frac}") if frac else whole
            result.price_vnd = int(val * 1_000_000)
        else:
            # "4tr5" / "1tr8" compact form (no space, no separator)
            m = re.search(r"(\d+)\s*tr\s*([1-9])\b", text, re.IGNORECASE)
            if m:
                result.price_vnd = int((int(m.group(1)) + int(m.group(2)) / 10) * 1_000_000)
            else:
                # "1500k" / "2500k" — room price in k (>= 500k; 3.8k = tiền điện, không phải)
                m = re.search(r"(\d{3,})\s*k\b", text, re.IGNORECASE)
                if m and int(m.group(1)) >= 500:
                    result.price_vnd = int(m.group(1)) * 1_000

        # Area
        m = re.search(r"(\d+[.,]?\d*)\s*(?:m\s*2|m2|m²|vuông)", text, re.IGNORECASE)
        if m:
            result.area_m2 = float(m.group(1).replace(",", "."))

        # Address: "ngõ X ...", "đường ...", "phố ...", "số nhà ...", landmark + "Hà Nội/quận"
        addr_patterns = [
            r"(?:địa chỉ|đ/c|đc)\s*[:：]?\s*([^\n,]{8,80})",
            r"(?:ngõ|ngách|hẻm)\s+[\d/]+[^\n,]{5,80}",
            r"(?:số nhà|số|nhà số)\s+[\d/]+[^\n,]{5,80}",
            r"đường\s+[^\n,]{3,60}",
            r"phố\s+[^\n,]{3,60}",
            # "số nhà 55 Đội Cấn, Ba Đình" / "1375 Giải Phóng" — number + street, no prefix
            r"(?<!\d)(\d{1,4}[A-Za-z]?(?:\s*/\s*\d+[A-Za-z]?)?)\s+([^\n,]{3,50})\s+(?:phường|quận|,|$)",
            # Landmark without street number: "sát BV Bạch Mai", "gần ngã tư", "cạnh trường BK"
            r"(?:sát|cạnh|gần|ngay|đối diện|ngay cạnh)\s+(?:bệnh viện|bệnh viện|trường|chợ|ngã tư|ngã ba|tòa|tập thể|cư xá)\s+[^\n,]{3,60}",
        ]
        matched_addr = None
        for pat in addr_patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                if m.groups() and len(m.groups()) > 1 and m.group(2):
                    addr = (m.group(1) + " " + m.group(2)).strip()
                else:
                    addr = m.group(0).strip()
                # Trim trailing junk like "Có điều hòa" / "giá X" 
                addr = re.split(r"\s*(?:có|giá|liên hệ|lh|điện nước|full|gần|ngay)\s+", addr, maxsplit=1)[0].rstrip(" ,")
                matched_addr = addr
                break

        if not matched_addr:
            # Fallback: any known street name, optionally prefixed by a number
            street = self._find_street(text)
            if street:
                matched_addr = street

        if matched_addr:
            # Append Hà Nội if not present
            if "hà nội" not in matched_addr.lower() and "ha noi" not in matched_addr.lower():
                matched_addr += ", Hà Nội"
            result.address = matched_addr

        # Phones
        result.phones = re.findall(r"(0[3|5|7|8|9]\d{8,9})", text)
        result.phones = list(dict.fromkeys(result.phones))[:5]

        # Amenities
        result.amenities = self._extract_amenities(text)

        return result

    def _extract_amenities(self, text: str) -> list[str]:
        known = [
            "điều hòa", "máy lạnh", "wifi", "máy giặt", "bếp", "bảo vệ", "camera",
            "gửi xe", "ban công", "thang máy", "nóng lạnh", "tủ lạnh", "khép kín",
        ]
        found = []
        t = text.lower()
        for kw in known:
            if kw in t and kw not in found:
                found.append(kw)
        return found

    # Common Hà Nội streets, esp. around Bách Khoa — used to recover an address
    # when a post writes just "1375 Giải Phóng" (no "đường/phố" prefix).
    KNOWN_STREETS = [
        "giải phóng", "trần đại nghĩa", "tạ quang bửu", "đại cồ việt", "lê thanh nghị",
        "bạch mai", "đền lừ", "trương định", "minh khai", "nguyễn anh ninh", "lê duẩn",
        "trần khát chân", "lò đúc", "thanh nhàn", "quỳnh mai", "vĩnh tuy", "yên lạc",
        "phạm định hồ", "bùi thị xuân", "nguyễn đức cảnh", "kim ngưu", "hoàng mai",
        "xã đàn", "khâm thiên", "phương mai", "kim liên", "láng hạ", "thái hà", "chùa bộc",
        "tây sơn", "trường chinh", "nguyễn trãi", "nguyễn xiển", "định công", "khuất duy tiến",
        "tô hiệu", "đỗ xuân hợp", "nguyễn văn cừ", "cầu giấy", "xuân thủy", "hoàng quốc việt",
        "phạm văn đồng", "trần cung", "phạm tuấn tài", "đội cấn", "liễu giai", "giảng võ",
        "nguyễn chí thanh", "kim mã", "thụy khuê", "an dương", "phú thượng", "nghi tàm",
    ]

    def _find_street(self, text: str) -> Optional[str]:
        """Return a street-anchored address substring if a known street appears."""
        t = text.lower()
        best = None
        for street in self.KNOWN_STREETS:
            idx = t.find(street)
            if idx == -1:
                continue
            # Include a leading house number if directly before the street name
            pre = text[max(0, idx - 10):idx].rstrip()
            num = re.search(r"(\d{1,4}[A-Za-z]?)\s*$", pre)
            prefix = num.group(1) + " " if num else ""
            seg = (prefix + text[idx:idx + 60]).split("\n")[0].rstrip(" .,-")
            # Keep only up to the first punctuation/flow that signals non-address text
            seg = re.split(r"\s+(?:có|giá|liên hệ|lh|điện nước|full|nhận|xem)\s+", seg, maxsplit=1)[0]
            seg = seg.rstrip(" ,.")
            if best is None or len(seg) > len(best):
                best = seg
        return best

    def _merge(self, primary: ExtractedListing, secondary: ExtractedListing) -> ExtractedListing:
        """Fill missing fields from AI extraction; prefer AI for title/address quality."""
        # Title: prefer AI title (usually more descriptive than raw first line)
        if secondary.title and secondary.title != primary.host_name:
            primary.title = secondary.title
        # Address: prefer AI address (regex picks up junk like "Có điều hòa")
        if secondary.address:
            primary.address = secondary.address
        # Other fields: fill only if missing
        for field in secondary.model_fields:
            if field in ("title", "address", "host_name"):
                continue
            pv = getattr(primary, field)
            sv = getattr(secondary, field)
            if pv in (None, [], "") and sv not in (None, [], ""):
                setattr(primary, field, sv)
        primary.confidence = max(primary.confidence, secondary.confidence * 0.8)
        return primary
