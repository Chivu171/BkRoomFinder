import asyncio
import json
import re
from typing import Optional
from pydantic import BaseModel, Field
from openai import AsyncOpenAI
from crawler.extractor import ExtractedListing


class AIParser:
    def __init__(self, settings):
        self.settings = settings
        self.client = None
        if settings.openrouter_api_key or settings.openai_api_key:
            self.client = self._create_client()

    def _create_client(self) -> AsyncOpenAI:
        if self.settings.llm_provider == "openrouter":
            return AsyncOpenAI(
                api_key=self.settings.openrouter_api_key,
                base_url=self.settings.openrouter_base_url,
            )
        else:
            return AsyncOpenAI(api_key=self.settings.openai_api_key)

    async def parse(self, html: str, site_config) -> ExtractedListing:
        """Parse listing using LLM."""
        if not self.client:
            print("No AI API key configured, skipping AI parse")
            return ExtractedListing(confidence=0.0)

        # Truncate HTML to fit context
        truncated_html = self._truncate_html(html, 8000)
        
        prompt = self._build_prompt(truncated_html)
        
        try:
            response = await self.client.chat.completions.create(
                model=self.settings.openrouter_model,
                messages=[
                    {"role": "system", "content": self._system_prompt()},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
                max_tokens=1500,
            )
            
            content = response.choices[0].message.content
            data = json.loads(content)
            return self._parse_response(data)
            
        except Exception as e:
            # Retry on 429 (rate limit) with backoff
            if "429" in str(e):
                for attempt in range(3):
                    await asyncio.sleep(10 * (attempt + 1))
                    print(f"    🔄 Rate limited, retrying ({attempt + 1}/3)...")
                    try:
                        response = await self.client.chat.completions.create(
                            model=self.settings.openrouter_model,
                            messages=[
                                {"role": "system", "content": self._system_prompt()},
                                {"role": "user", "content": prompt},
                            ],
                            temperature=0.1,
                            response_format={"type": "json_object"},
                            max_tokens=1500,
                        )
                        content = response.choices[0].message.content
                        data = json.loads(content)
                        return self._parse_response(data)
                    except Exception as retry_err:
                        if "429" not in str(retry_err) or attempt == 2:
                            print(f"AI Parser error: {retry_err}")
                            return ExtractedListing(confidence=0.0)
            print(f"AI Parser error: {e}")
            return ExtractedListing(confidence=0.0)

    def _system_prompt(self) -> str:
        return """Bạn là AI trích xuất thông tin phòng trọ từ HTML trang web Việt Nam.
Trích xuất các trường sau và trả về JSON hợp lệ:
- title: tiêu đề phòng
- price_vnd: giá thuê (VNĐ/tháng, số nguyên)
- area_m2: diện tích (số thực)
- address: địa chỉ đầy đủ
- description: mô tả phòng
- images: mảng URL hình ảnh
- phones: mảng số điện thoại (chỉ số, 10-11 chữ số)
- amenities: mảng tiện nghi (chuẩn hóa: điều hòa, wifi, máy giặt, bếp, bảo vệ, camera, gửi xe, ban công, thang máy, nóng lạnh, tủ lạnh)
- host_name: tên chủ trọ/môi giới
- confidence: độ tin cậy 0-1

Nếu không tìm thấy thông tin, để null hoặc mảng rỗng."""

    def _fb_system_prompt(self) -> str:
        return """Bạn là AI trích xuất thông tin phòng trọ từ bài đăng Facebook (text thuần, không HTML).
Trích xuất các trường sau và trả về JSON hợp lệ:
- title: tiêu đề ngắn gọn mô tả phòng (VD: "Cho thuê phòng ngõ 75 Giải Phóng 2,5 triệu"). KHÔNG dùng tên người đăng.
- price_vnd: giá thuê (VNĐ/tháng, số nguyên — VD "2,5 triệu" → 2500000)
- area_m2: diện tích (số thực)
- address: CHỈ phần địa chỉ thật (số nhà, ngõ, phố, quận, Hà Nội). KHÔNG kèm mô tả, KHÔNG kèm tiện nghi, KHÔNG kèm giá.
- description: toàn bộ nội dung bài đăng
- phones: mảng số điện thoại (chỉ số, 10-11 chữ số)
- amenities: mảng tiện nghi (chuẩn hóa: điều hòa, wifi, máy giặt, bếp, bảo vệ, camera, gửi xe, ban công, thang máy, nóng lạnh, tủ lạnh)
- host_name: tên người đăng
- confidence: độ tin cậy 0-1

Nếu bài không phải cho thuê phòng (tìm ở ghép, tư vấn, rao vặt khác), trả về confidence: 0.
Chỉ trả về JSON hợp lệ, không thêm text khác."""

    async def parse_fb_post(self, post: dict) -> ExtractedListing:
        """Parse a plain-text Facebook post using LLM."""
        if not self.client:
            return ExtractedListing(confidence=0.0)

        text = post.get("text", "")[:4000]

        prompt = f"""Bài đăng Facebook:
{text}

Trích xuất thông tin và trả về JSON."""

        try:
            response = await self.client.chat.completions.create(
                model=self.settings.openrouter_model,
                messages=[
                    {"role": "system", "content": self._fb_system_prompt()},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
                max_tokens=800,
            )
            content = response.choices[0].message.content
            data = json.loads(content)
            if not isinstance(data, dict):
                raise ValueError(f"LLM returned non-object JSON: {type(data).__name__}")
            parsed = self._parse_response(data)
            if parsed.host_name is None and post.get("author"):
                parsed.host_name = post["author"]
            return parsed
        except Exception as e:
            if "429" in str(e):
                await asyncio.sleep(10)
            print(f"FB AI Parser error: {e}")
            return ExtractedListing(confidence=0.0)

    def _build_prompt(self, html: str) -> str:
        return f"""HTML trang chi tiết phòng trọ:
{html}

Trích xuất thông tin và trả về JSON."""

    def _parse_response(self, data: dict) -> ExtractedListing:
        return ExtractedListing(
            title=data.get("title"),
            price_vnd=data.get("price_vnd"),
            area_m2=data.get("area_m2"),
            address=data.get("address"),
            description=data.get("description"),
            images=data.get("images", []),
            phones=self._normalize_phones(data.get("phones", [])),
            amenities=self._normalize_amenities(data.get("amenities", [])),
            host_name=data.get("host_name"),
            confidence=data.get("confidence", 0.7),
        )

    def _normalize_phones(self, phones: list) -> list[str]:
        normalized = []
        for p in phones:
            if isinstance(p, str):
                digits = re.sub(r"[^\d]", "", p)
                if 10 <= len(digits) <= 11 and digits not in normalized:
                    normalized.append(digits)
        return normalized[:5]

    def _normalize_amenities(self, amenities: list) -> list[str]:
        known = {
            "điều hòa": ["dieu hoa", "air conditioner", "ac", "máy lạnh", "may lanh"],
            "wifi": ["wi-fi", "internet", "wifi free"],
            "máy giặt": ["may giat", "washing machine"],
            "bếp": ["bep", "kitchen", "nấu ăn", "nau an"],
            "bảo vệ": ["bao ve", "security", "guard", "bảo vệ 24/7"],
            "camera": ["cctv", "camera giám sát"],
            "gửi xe": ["gui xe", "parking", "bãi xe", "bai xe"],
            "ban công": ["ban cong", "balcony"],
            "thang máy": ["thang may", "elevator", "lift"],
            "nóng lạnh": ["nong lanh", "water heater", "máy nóng lạnh"],
            "tủ lạnh": ["tu lanh", "fridge", "refrigerator"],
        }
        
        normalized = []
        for a in amenities:
            if not isinstance(a, str):
                continue
            a_lower = a.lower().strip()
            matched = False
            for std, variants in known.items():
                if a_lower == std or a_lower in variants:
                    if std not in normalized:
                        normalized.append(std)
                    matched = True
                    break
            if not matched and a_lower not in normalized:
                normalized.append(a_lower)
        return normalized

    def _truncate_html(self, html: str, max_chars: int) -> str:
        if len(html) <= max_chars:
            return html
        # Try to keep meaningful parts
        soup = BeautifulSoup(html, "lxml")
        # Remove scripts, styles
        for tag in soup(["script", "style", "noscript", "iframe", "svg"]):
            tag.decompose()
        text = soup.get_text(separator=" ", strip=True)
        return text[:max_chars]


# Need BeautifulSoup for truncate
from bs4 import BeautifulSoup