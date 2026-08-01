import asyncio
import re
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

# Keywords strongly indicating NOT a rental post
EXCLUDE_KEYWORDS = [
    "xin tư vấn", "nhờ tư vấn", "nên chọn", "không nên", "cảnh báo",
    "lừa đảo", "kinh nghiệm", "mẹo", "review",
]


class FacebookCrawler:
    """Crawl Facebook Groups without login (headless). Filters to rental posts."""

    def __init__(self, settings, parser, geocoder, embedder, supabase):
        self.settings = settings
        self.parser = parser
        self.geocoder = geocoder
        self.embedder = embedder
        self.supabase = supabase

    async def crawl_groups(self, site_config: SiteConfig, context, crawl_log_id: str) -> dict:
        """Crawl all configured FB groups."""
        groups = site_config.groups or []
        items_found = 0
        items_new = 0
        items_updated = 0
        errors = []

        for group_url in groups:
            print(f"  📘 Group: {group_url}")
            try:
                posts = await self._extract_group_posts(context, group_url, site_config)
                print(f"    Found {len(posts)} posts")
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
            except Exception as e:
                errors.append(f"{group_url}: {str(e)}")
                print(f"    ❌ Error crawling group {group_url}: {e}")

            await asyncio.sleep(site_config.rate_limit_ms / 1000)

        return {
            "items_found": items_found,
            "items_new": items_new,
            "items_updated": items_updated,
            "errors": errors,
        }

    async def _extract_group_posts(self, context, group_url: str, site_config: SiteConfig) -> list[dict]:
        """Extract top-level posts from a group page (filtering out comments)."""
        page = await context.new_page()
        posts = []
        try:
            await page.goto(group_url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(6000)

            # Scroll to trigger lazy loading
            for _ in range(4):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(2000)

            articles = page.locator("div[role='article']")
            count = await articles.count()
            print(f"      Raw articles: {count}")

            seen_permalinks = set()
            for i in range(count):
                try:
                    el = articles.nth(i)
                    text = await el.inner_text(timeout=3000)
                    if not text.strip():
                        continue

                    # Get permalink (post or comment)
                    links = await el.locator("a[href*='/groups/']").evaluate_all(
                        "els => els.map(e => e.href)"
                    )
                    permalink = None
                    for href in links:
                        if "/posts/" in href or "?story_fbid=" in href:
                            permalink = href.split("&__cft__")[0].split("&__tn__")[0]
                            break

                    # Expand long posts
                    try:
                        more_btn = el.get_by_text("Xem thêm", exact=False).first
                        if await more_btn.is_visible(timeout=1000):
                            await more_btn.click()
                            await page.wait_for_timeout(1200)
                            text = await el.inner_text(timeout=3000)
                    except:
                        pass

                    # Strip comments *within* this article (for top-level posts, keep
                    # only post content; standalone rental comments become their own items)
                    clean_text = self._clean_post_text(text)

                    # Only keep rental posts/comments
                    if not self._is_rental_post(clean_text):
                        continue

                    # Dedupe by permalink
                    dedupe_key = permalink or clean_text[:80]
                    if dedupe_key in seen_permalinks:
                        continue
                    seen_permalinks.add(dedupe_key)

                    author = self._extract_author(text)
                    is_comment = "comment_id=" in (permalink or "")

                    posts.append({
                        "permalink": permalink,
                        "author": author,
                        "text": clean_text,
                        "is_comment": is_comment,
                    })
                except Exception as e:
                    continue
        finally:
            await page.close()

        return posts

    def _is_rental_post(self, text: str) -> bool:
        """Heuristic: is this a room-for-rent post?"""
        t = text.lower()
        # Exclude clearly non-rental
        for kw in EXCLUDE_KEYWORDS:
            if kw in t:
                return False
        # Must match a rental keyword OR contain a price in VND range
        matched = any(kw in t for kw in RENTAL_KEYWORDS)
        if not matched:
            return False
        # Strong signal: price + area
        has_price = bool(re.search(r"\d+[.,]?\d*\s*(tr|triệu|trieu|k)\b", t, re.IGNORECASE))
        has_area = bool(re.search(r"\d+\s*(m\s*2|m2|m²|vuông)", t, re.IGNORECASE))
        return has_price or has_area or "cho thuê" in t or "phòng trọ" in t or "pass" in t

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
            if re.match(r"^(\d+|Tất cả cảm xúc|Thích|Bình luận|Chia sẻ|Xem thêm bình luận|.*giờ|.*phút|.*ngày)$", line):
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

        # If critical fields missing, use AI parser on the post text
        needs_ai = extracted.price_vnd is None or extracted.address is None or extracted.area_m2 is None
        if needs_ai:
            print(f"    🤖 Using AI parser for FB post (missing fields)")
            ai_extracted = await self.parser.parse_fb_post(post)
            extracted = self._merge(extracted, ai_extracted)

        if extracted.price_vnd is None:
            print(f"    ⏭️  Skipping post — no price extracted (DB requires price_vnd)")
            return "skipped"

        if extracted.address is None:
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

        # Title = first meaningful line or snippet (skip author name line)
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        first_line = lines[0][:120] if lines else text[:120]
        author = post.get("author")
        if author and first_line == author:
            result.title = lines[1][:120] if len(lines) > 1 else first_line
        else:
            result.title = first_line

        # Price
        m = re.search(r"(\d+[.,]?\d*)\s*(tr|triệu|trieu)(?:\s*5)?\b", text, re.IGNORECASE)
        if m:
            val = float(m.group(1).replace(",", "."))
            result.price_vnd = int(val * 1_000_000)
        else:
            m = re.search(r"(\d+[.,]?\d*)\s*k\b", text, re.IGNORECASE)
            if m:
                result.price_vnd = int(float(m.group(1).replace(",", ".")) * 1_000)

        # Area
        m = re.search(r"(\d+[.,]?\d*)\s*(?:m\s*2|m2|m²|vuông)", text, re.IGNORECASE)
        if m:
            result.area_m2 = float(m.group(1).replace(",", "."))

        # Address: "ngõ X ...", "đường ...", "phố ...", ends with Hà Nội/quận
        addr_patterns = [
            r"(?:địa chỉ|đ/c|đc)\s*[:：]?\s*([^\n,]{8,80})",
            r"(?:ngõ|ngách)\s+[\d/]+[^\n,]{5,80}",
            r"đường\s+[^\n,]{3,60}",
            r"phố\s+[^\n,]{3,60}",
        ]
        for pat in addr_patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                addr = m.group(0).strip()
                # Append Hà Nội if not present
                if "hà nội" not in addr.lower() and "ha noi" not in addr.lower():
                    addr += ", Hà Nội"
                result.address = addr
                break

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
