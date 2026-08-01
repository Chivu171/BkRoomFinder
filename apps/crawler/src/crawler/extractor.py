import re
import json
from typing import Optional
from pydantic import BaseModel, Field
from playwright.async_api import Page
from bs4 import BeautifulSoup
from crawler.config import SiteConfig, SelectorConfig, DEFAULT_SELECTORS


class ExtractedListing(BaseModel):
    title: Optional[str] = None
    price_vnd: Optional[int] = None
    area_m2: Optional[float] = None
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    district: Optional[str] = None
    ward: Optional[str] = None
    distance_to_bk_m: Optional[int] = None
    description: Optional[str] = None
    images: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    amenities: list[str] = Field(default_factory=list)
    host_name: Optional[str] = None
    confidence: float = 0.0

    def to_db_dict(self) -> dict:
        return {
            "title": self.title,
            "price_vnd": self.price_vnd,
            "area_m2": self.area_m2,
            "address": self.address,
            "lat": self.lat,
            "lng": self.lng,
            "district": self.district,
            "ward": self.ward,
            "distance_to_bk_m": self.distance_to_bk_m,
            "images": self.images,
            "phones": self.phones,
            "amenities": self.amenities,
            "host_name": self.host_name,
        }


class ListingExtractor:
    def __init__(self, sites_config: dict):
        self.sites_config = sites_config

    async def extract_listing_urls(self, page: Page, site_config: SiteConfig) -> list[str]:
        """Extract listing URLs from a list/search page."""
        urls = []
        
        # Wait for listings to load - try multiple selectors
        selector = site_config.list_selector
        try:
            await page.wait_for_selector(selector, timeout=10000)
        except:
            # Try fallback selectors
            fallback_selectors = [
                "a[href*='phong-tro']",
                "a[href*='cho-thue']",
                ".item a",
                ".post a",
                ".listing a",
                "[data-id] a",
                "a[href]",
            ]
            for fs in fallback_selectors:
                try:
                    await page.wait_for_selector(fs, timeout=5000)
                    selector = fs
                    break
                except:
                    continue
        
        # DEBUG: Save page HTML for inspection
        html = await page.content()
        with open(f"debug_{site_config.key}.html", "w", encoding="utf-8") as f:
            f.write(html)
        print(f"  DEBUG: Saved page HTML to debug_{site_config.key}.html ({len(html)} chars)")
        
        # Get all listing elements
        elements = await page.query_selector_all(selector)
        print(f"  Found {len(elements)} elements with selector: {selector}")
        
        for el in elements:
            try:
                # If the element is itself a link, use it directly
                tag = await el.evaluate("el => el.tagName")
                link = el
                if tag.lower() != "a":
                    link = await el.query_selector("a[href]")
                if not link:
                    continue
                href = await link.get_attribute("href")
                if href:
                    # Make absolute URL
                    if href.startswith("/"):
                        href = site_config.base_url + href
                    elif not href.startswith("http"):
                        href = site_config.base_url + "/" + href
                    urls.append(href)
            except:
                continue
        
        # Deduplicate
        seen = set()
        unique_urls = []
        for url in urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        return unique_urls

    async def extract(self, page: Page, html: str, site_config: SiteConfig) -> ExtractedListing:
        """Extract structured data from listing page."""
        selectors = site_config.detail_selectors or DEFAULT_SELECTORS
        soup = BeautifulSoup(html, "lxml")
        
        result = ExtractedListing()
        confidence_scores = []

        # Title
        result.title = self._extract_text(soup, selectors.title)
        confidence_scores.append(1.0 if result.title else 0.0)

        # Price
        price_text = self._extract_text(soup, selectors.price)
        result.price_vnd = self._parse_price(price_text)
        confidence_scores.append(1.0 if result.price_vnd else 0.0)

        # Area
        area_text = self._extract_text(soup, selectors.area)
        result.area_m2 = self._parse_area(area_text)
        confidence_scores.append(1.0 if result.area_m2 else 0.0)

        # Address
        result.address = self._extract_text(soup, selectors.address)
        if result.address:
            result.district, result.ward = self._parse_district_ward(result.address)
        confidence_scores.append(1.0 if result.address else 0.0)

        # Description
        result.description = self._extract_text(soup, selectors.description)
        confidence_scores.append(0.5 if result.description else 0.0)

        # Images
        result.images = self._extract_images(soup, selectors.images, site_config.base_url)
        confidence_scores.append(min(1.0, len(result.images) * 0.2))

        # Phones
        result.phones = self._extract_phones(soup, selectors.phones, html)
        confidence_scores.append(min(1.0, len(result.phones) * 0.5))

        # Amenities
        result.amenities = self._extract_amenities(soup, selectors.amenities, html)
        confidence_scores.append(min(1.0, len(result.amenities) * 0.15))

        # Host name
        result.host_name = self._extract_text(soup, selectors.host_name)
        confidence_scores.append(0.5 if result.host_name else 0.0)

        # Overall confidence
        result.confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0
        
        return result

    def _extract_text(self, soup: BeautifulSoup, selector: str) -> Optional[str]:
        """Try multiple selectors, return first match."""
        for sel in selector.split(","):
            sel = sel.strip()
            try:
                el = soup.select_one(sel)
                if el:
                    text = el.get_text(strip=True)
                    if text:
                        return text
            except:
                continue
        return None

    def _extract_images(self, soup: BeautifulSoup, selector: str, base_url: str) -> list[str]:
        images = []
        for sel in selector.split(","):
            sel = sel.strip()
            try:
                els = soup.select(sel)
                for el in els:
                    src = el.get("src") or el.get("data-src") or el.get("data-lazy")
                    if src:
                        if src.startswith("//"):
                            src = "https:" + src
                        elif src.startswith("/"):
                            src = base_url + src
                        if src not in images:
                            images.append(src)
            except:
                continue
        return images[:20]  # Limit

    def _extract_phones(self, soup: BeautifulSoup, selector: str, html: str) -> list[str]:
        phones = []
        
        # From selector
        for sel in selector.split(","):
            sel = sel.strip()
            try:
                els = soup.select(sel)
                for el in els:
                    text = el.get_text(strip=True)
                    found = self._find_phones(text)
                    phones.extend(found)
            except:
                continue
        
        # From full HTML (regex)
        found = self._find_phones(html)
        phones.extend(found)
        
        # Normalize and deduplicate
        normalized = []
        for p in phones:
            p = re.sub(r"[^\d]", "", p)
            if len(p) >= 10 and p not in normalized:
                normalized.append(p)
        
        return normalized[:5]

    def _find_phones(self, text: str) -> list[str]:
        """Find Vietnamese phone numbers in text."""
        # VN phone patterns: 0xxxxxxxxx (10-11 digits)
        pattern = r"(0[3|5|7|8|9]\d{8,9})"
        return re.findall(pattern, text)

    def _extract_amenities(self, soup: BeautifulSoup, selector: str, html: str) -> list[str]:
        amenities = []
        known_amenities = [
            "điều hòa", "dieu hoa", "air conditioner", "ac",
            "wifi", "wi-fi", "internet",
            "máy giặt", "may giat", "washing machine",
            "bếp", "bep", "kitchen", "nấu ăn",
            "bảo vệ", "bao ve", "security", "guard",
            "camera", "cctv",
            "gửi xe", "gui xe", "parking", "bãi xe",
            "ban công", "ban cong", "balcony",
            "thang máy", "thang may", "elevator", "lift",
            "nóng lạnh", "nong lanh", "water heater",
            "tủ lạnh", "tu lanh", "fridge", "refrigerator",
            "máy lạnh", "may lanh",
        ]
        
        # From selector elements
        for sel in selector.split(","):
            sel = sel.strip()
            try:
                els = soup.select(sel)
                for el in els:
                    text = el.get_text(strip=True).lower()
                    for amenity in known_amenities:
                        if amenity in text and amenity not in amenities:
                            amenities.append(amenity)
            except:
                continue
        
        # From full text
        html_lower = html.lower()
        for amenity in known_amenities:
            if amenity in html_lower and amenity not in amenities:
                amenities.append(amenity)
        
        # Normalize names
        normalized = []
        amenity_map = {
            "dieu hoa": "điều hòa", "air conditioner": "điều hòa", "ac": "điều hòa",
            "wi-fi": "wifi", "internet": "wifi",
            "may giat": "máy giặt", "washing machine": "máy giặt",
            "bep": "bếp", "kitchen": "bếp", "nau an": "bếp",
            "bao ve": "bảo vệ", "security": "bảo vệ", "guard": "bảo vệ",
            "cctv": "camera",
            "gui xe": "gửi xe", "parking": "gửi xe", "bai xe": "gửi xe",
            "ban cong": "ban công", "balcony": "ban công",
            "thang may": "thang máy", "elevator": "thang máy", "lift": "thang máy",
            "nong lanh": "nóng lạnh", "water heater": "nóng lạnh",
            "tu lanh": "tủ lạnh", "fridge": "tủ lạnh", "refrigerator": "tủ lạnh",
            "may lanh": "máy lạnh",
        }
        for a in amenities:
            norm = amenity_map.get(a, a)
            if norm not in normalized:
                normalized.append(norm)
        
        return normalized

    def _parse_price(self, text: Optional[str]) -> Optional[int]:
        if not text:
            return None
        
        text = text.lower().replace(",", ".").replace(" ", "")
        
        # Match patterns like: 3.5tr, 3tr5, 3500000, 3.5 triệu, 3trieu
        patterns = [
            (r"(\d+[.\d]*)\s*tr(?:i[ệu]u)?", 1_000_000),
            (r"(\d+[.\d]*)\s*k", 1_000),
            (r"(\d+[.\d]*)\s*ngh(?:i[æ]n)?", 1_000),
            (r"(\d+[.\d]*)\s*tr[ắa]m", 100_000),
            (r"(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{3})*)", 1),  # 3,500,000
        ]
        
        for pattern, multiplier in patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    val = float(match.group(1).replace(",", ""))
                    return int(val * multiplier)
                except:
                    continue
        
        # Try direct number
        try:
            return int(re.sub(r"[^\d]", "", text))
        except:
            return None

    def _parse_area(self, text: Optional[str]) -> Optional[float]:
        if not text:
            return None
        
        # Match patterns like: 20m2, 20 m², 20m vuong, 25 m 2 (space-separated sup)
        match = re.search(r"(\d+[.\d]*)\s*(?:m\s*2|m²|m\s*v(?:u(?:o(?:n)?g)?)?|vuông)", text, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1))
            except:
                pass
        return None

    def _parse_district_ward(self, address: str) -> tuple[Optional[str], Optional[str]]:
        """Extract district and ward from address."""
        districts = [
            "Hai Bà Trưng", "Đống Đa", "Cầu Giấy", "Thanh Xuân",
            "Hoàng Mai", "Long Biên", "Bắc Từ Liêm", "Nam Từ Liêm",
            "Ba Đình", "Tây Hồ", "Hà Đông", "Sơn La", "Đan Phượng",
        ]
        
        found_district = None
        for d in districts:
            if d.lower() in address.lower():
                found_district = d
                break
        
        # Ward extraction would need more sophisticated parsing
        return found_district, None