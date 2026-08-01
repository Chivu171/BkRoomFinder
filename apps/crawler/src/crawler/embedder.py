from typing import Optional
from openai import AsyncOpenAI
from crawler.extractor import ExtractedListing

# Embedding model + dimensions (must match listings.embedding VECTOR(1536))
# On OpenRouter the model id is prefixed with the provider (openai/text-embedding-3-small)
EMBEDDING_MODEL = "text-embedding-3-small"
OPENROUTER_EMBEDDING_MODEL = "openai/text-embedding-3-small"
EMBEDDING_DIMS = 1536


class Embedder:
    """Generate vector embeddings for listings. Optional: without an API key, returns None.

    Works with both OpenAI (direct) and OpenRouter (via /api/v1/embeddings).
    """

    def __init__(self, settings):
        self.settings = settings
        self.client = None
        if settings.openrouter_api_key:
            self.client = AsyncOpenAI(
                api_key=settings.openrouter_api_key,
                base_url=settings.openrouter_base_url,
            )
        elif settings.openai_api_key:
            self.client = AsyncOpenAI(api_key=settings.openai_api_key)

    @property
    def _model(self) -> str:
        return OPENROUTER_EMBEDDING_MODEL if self.settings.openrouter_api_key else EMBEDDING_MODEL

    async def embed(self, extracted: ExtractedListing) -> Optional[list[float]]:
        """Return embedding vector for a listing, or None if not available."""
        if not self.client:
            print("    🧠 No embedding API key, skipping embedding")
            return None

        text = self._build_text(extracted)
        if not text:
            return None

        try:
            resp = await self.client.embeddings.create(
                model=self._model,
                input=text,
                dimensions=EMBEDDING_DIMS,
            )
            return resp.data[0].embedding
        except Exception as e:
            print(f"    ⚠️ Embedding error: {e}")
            return None

    @staticmethod
    def _build_text(extracted: ExtractedListing) -> str:
        parts = []
        if extracted.title:
            parts.append(f"Tiêu đề: {extracted.title}")
        if extracted.price_vnd:
            parts.append(f"Giá: {extracted.price_vnd} VND/tháng")
        if extracted.area_m2:
            parts.append(f"Diện tích: {extracted.area_m2} m2")
        if extracted.address:
            parts.append(f"Địa chỉ: {extracted.address}")
        if extracted.description:
            parts.append(f"Mô tả: {extracted.description}")
        if extracted.amenities:
            parts.append(f"Tiện nghi: {', '.join(extracted.amenities)}")
        return "\n".join(parts)
