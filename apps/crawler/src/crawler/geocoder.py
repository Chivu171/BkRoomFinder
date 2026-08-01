import asyncio
import math
from typing import Optional
import httpx


class Geocoder:
    """Geocode Vietnamese addresses to lat/lng using free OpenStreetMap Nominatim."""

    BASE_URL = "https://nominatim.openstreetmap.org/search"
    # Bounding box for Hanoi area (lon_min, lat_min, lon_max, lat_max)
    HANOI_BBOX = "105.2,20.8,106.1,21.4"

    def __init__(self, timeout: float = 10.0):
        self.client = httpx.AsyncClient(timeout=timeout, headers={
            "User-Agent": "BkRoomFinder/1.0 (room-aggregator-for-students; contact: admin@bkroomfinder.example)",
            "Accept-Language": "vi,en;q=0.8",
        })

    async def geocode(self, address: str) -> tuple[Optional[float], Optional[float]]:
        """Return (lat, lng) for an address, or (None, None)."""
        if not address or not address.strip():
            return None, None

        query = self._normalize_query(address)

        # Try full address first, then fall back to district/ward only
        for q in [query, self._shorten_query(query)]:
            lat, lng = await self._search(q)
            if lat and lng:
                return lat, lng

            await asyncio.sleep(1)  # Nominatim rate limit: 1 req/s

        return None, None

    async def _search(self, query: str) -> tuple[Optional[float], Optional[float]]:
        try:
            resp = await self.client.get(
                self.BASE_URL,
                params={
                    "q": query,
                    "format": "json",
                    "limit": 1,
                    "countrycodes": "vn",
                    "viewbox": self.HANOI_BBOX,
                    "bounded": 1,
                    "addressdetails": 1,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"])
        except Exception as e:
            print(f"    ⚠️ Geocode error for '{query[:60]}': {e}")
        return None, None

    def _normalize_query(self, address: str) -> str:
        """Normalize Vietnamese address for geocoding."""
        addr = self._strip_diacritics(address.lower())
        # Remove common listing prefixes
        for prefix in ["dia chi:", "d/c:", "address:", "lien he:", "hotline:"]:
            addr = addr.replace(prefix, "")
        # Remove district/ward designators that can confuse the geocoder
        for token in ["quan", "huyen", "phuong", "xa"]:
            addr = addr.replace(token, " ")
        return " ".join(addr.split()).strip()

    @staticmethod
    def _strip_diacritics(text: str) -> str:
        """Remove Vietnamese diacritics so Nominatim can match ASCII queries."""
        if not text:
            return text
        mapping = {
            "đ": "d", "Đ": "D",
            "à": "a", "á": "a", "ả": "a", "ã": "a", "ạ": "a",
            "ă": "a", "ằ": "a", "ắ": "a", "ẳ": "a", "ẵ": "a", "ặ": "a",
            "â": "a", "ầ": "a", "ấ": "a", "ẩ": "a", "ẫ": "a", "ậ": "a",
            "è": "e", "é": "e", "ẻ": "e", "ẽ": "e", "ẹ": "e",
            "ê": "e", "ề": "e", "ế": "e", "ể": "e", "ễ": "e", "ệ": "e",
            "ì": "i", "í": "i", "ỉ": "i", "ĩ": "i", "ị": "i",
            "ò": "o", "ó": "o", "ỏ": "o", "õ": "o", "ọ": "o",
            "ô": "o", "ồ": "o", "ố": "o", "ổ": "o", "ỗ": "o", "ộ": "o",
            "ơ": "o", "ờ": "o", "ớ": "o", "ở": "o", "ỡ": "o", "ợ": "o",
            "ù": "u", "ú": "u", "ủ": "u", "ũ": "u", "ụ": "u",
            "ư": "u", "ừ": "u", "ứ": "u", "ử": "u", "ữ": "u", "ự": "u",
            "ỳ": "y", "ý": "y", "ỷ": "y", "ỹ": "y", "ỵ": "y",
            "À": "A", "Á": "A", "Ả": "A", "Ã": "A", "Ạ": "A",
            "Ă": "A", "Ằ": "A", "Ắ": "A", "Ẳ": "A", "Ẵ": "A", "Ặ": "A",
            "Â": "A", "Ầ": "A", "Ấ": "A", "Ẩ": "A", "Ẫ": "A", "Ậ": "A",
            "È": "E", "É": "E", "Ẻ": "E", "Ẽ": "E", "Ẹ": "E",
            "Ê": "E", "Ề": "E", "Ế": "E", "Ể": "E", "Ễ": "E", "Ệ": "E",
            "Ì": "I", "Í": "I", "Ỉ": "I", "Ĩ": "I", "Ị": "I",
            "Ò": "O", "Ó": "O", "Ỏ": "O", "Õ": "O", "Ọ": "O",
            "Ô": "O", "Ồ": "O", "Ố": "O", "Ổ": "O", "Ỗ": "O", "Ộ": "O",
            "Ơ": "O", "Ờ": "O", "Ớ": "O", "Ở": "O", "Ỡ": "O", "Ợ": "O",
            "Ù": "U", "Ú": "U", "Ủ": "U", "Ũ": "U", "Ụ": "U",
            "Ư": "U", "Ừ": "U", "Ứ": "U", "Ử": "U", "Ữ": "U", "Ự": "U",
            "Ỳ": "Y", "Ý": "Y", "Ỷ": "Y", "Ỹ": "Y", "Ỵ": "Y",
        }
        return "".join(mapping.get(ch, ch) for ch in text)

    def _shorten_query(self, query: str) -> str:
        """Fallback: extract district + Hà Nội."""
        parts = [p.strip() for p in query.replace(",", " ").split() if p.strip()]
        # Last few meaningful tokens + Hà Nội
        tail = " ".join(parts[-4:]) if len(parts) > 4 else query
        return f"{tail}, Hà Nội, Việt Nam"

    @staticmethod
    def haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
        """Great-circle distance in meters."""
        R = 6371000
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        d_phi = math.radians(lat2 - lat1)
        d_lambda = math.radians(lng2 - lng1)
        a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
        return int(2 * R * math.asin(math.sqrt(a)))
