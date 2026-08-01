import os
from typing import Optional
from supabase import create_client, Client
from postgrest import APIResponse


class SupabaseCrawlerClient:
    def __init__(self, settings):
        self.settings = settings
        self.client: Client = create_client(
            settings.supabase_url,
            settings.supabase_service_key
        )

    # Raw listings
    async def save_raw_listing(self, data: dict) -> str:
        """Upsert raw HTML to raw_listings table (by source_url)."""
        response = self.client.table("raw_listings") \
            .upsert(data, on_conflict="source_url") \
            .execute()
        if response.data:
            return response.data[0]["id"]
        raise Exception(f"Failed to save raw listing: {response.error}")

    async def get_raw_listing(self, source_url: str) -> Optional[dict]:
        response = self.client.table("raw_listings").select("*").eq("source_url", source_url).execute()
        return response.data[0] if response.data else None

    # Listings (cleaned)
    async def get_listing_by_url(self, source_url: str) -> Optional[dict]:
        response = self.client.table("listings").select("id").eq("source_url", source_url).limit(1).execute()
        return response.data[0] if response.data else None

    async def insert_listing(self, data: dict) -> dict:
        response = self.client.table("listings").insert(data).execute()
        if response.data:
            return response.data[0]
        raise Exception(f"Failed to insert listing: {response.error}")

    async def update_listing(self, listing_id: str, data: dict) -> dict:
        response = self.client.table("listings").update(data).eq("id", listing_id).execute()
        if response.data:
            return response.data[0]
        raise Exception(f"Failed to update listing: {response.error}")

    # Crawl logs
    async def create_crawl_log(self, data: dict) -> dict:
        response = self.client.table("crawl_logs").insert(data).execute()
        if response.data:
            return response.data[0]
        raise Exception(f"Failed to create crawl log: {response.error}")

    async def update_crawl_log(self, log_id: str, data: dict) -> dict:
        response = self.client.table("crawl_logs").update(data).eq("id", log_id).execute()
        if response.data:
            return response.data[0]
        raise Exception(f"Failed to update crawl log: {response.error}")