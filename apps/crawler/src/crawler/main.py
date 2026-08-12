import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from crawler.config import SiteConfig, load_sites_config
from crawler.browser import BrowserManager
from crawler.extractor import ListingExtractor
from crawler.parser import AIParser
from crawler.geocoder import Geocoder
from crawler.embedder import Embedder
from crawler.facebook import FacebookCrawler
from crawler.supabase_client import SupabaseCrawlerClient


class CrawlerSettings(BaseSettings):
    supabase_url: str
    supabase_service_key: str
    openai_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "google/gemma-4-26b-a4b-it:free"
    crawler_proxy_url: Optional[str] = None
    user_agents: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36;Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    llm_provider: str = "openrouter"
    bk_lat: float = 21.0026
    bk_lng: float = 105.8445
    storage_state: Optional[str] = None  # path to saved browser session (FB login cookies)
    crawl_strategy: str = "playwright"   # or "crawler4ai" for Crawler4AI-first
    headless: bool = True                 # browser headless mode
    fb_max_wanted_posts: int = 30         # harvest comments from up to N wanted posts
    fb_max_offers_per_post: int = 40      # max rental-offer comments kept per wanted post
    fb_harvest_parallel: int = 3          # concurrent comment-harvest pages
    fb_harvest_budget_sec: int = 600      # total time budget for comment harvesting
    fb_use_ai_for_comments: bool = True   # AI fallback for comments with phone but no address

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "allow"
    }


class Crawler:
    def __init__(self, settings: CrawlerSettings):
        self.settings = settings
        self.sites_config = load_sites_config()
        self.browser = BrowserManager(settings)
        self.extractor = ListingExtractor(self.sites_config)
        self.parser = AIParser(settings)
        self.geocoder = Geocoder()
        self.embedder = Embedder(settings)
        self.supabase = SupabaseCrawlerClient(settings)
        self.facebook = FacebookCrawler(settings, self.parser, self.geocoder, self.embedder, self.supabase)

    async def crawl_site(self, site_key: str, max_pages: Optional[int] = None) -> dict:
        """Crawl a single site."""
        site_config = self.sites_config.get(site_key)
        if not site_config:
            raise ValueError(f"Unknown site: {site_key}")

        print(f"🚀 Starting crawl: {site_config.name}")
        
        crawl_log = await self.supabase.create_crawl_log({
            "source_name": site_key,
            "status": "running",
            "items_found": 0,
            "items_new": 0,
            "items_updated": 0,
        })

        crawl_log_id = crawl_log["id"]

        items_found = 0
        items_new = 0
        items_updated = 0
        errors = []

        try:
            async with self.browser.get_context(site_config) as context:
                # Facebook groups: special crawl path (no search_url)
                if site_config.key == "facebook_groups":
                    fb_result = await self.facebook.crawl_groups(site_config, context, crawl_log_id)
                    items_found = fb_result["items_found"]
                    items_new = fb_result["items_new"]
                    items_updated = fb_result["items_updated"]
                    errors = fb_result["errors"]
                    # Track blocked groups in crawl log
                    if fb_result.get("groups_blocked", 0) > 0:
                        print(f"  ⚠️  {fb_result['groups_blocked']} FB group(s) blocked — web sources continue unaffected")
                else:
                    page = await context.new_page()
                    
                    # Navigate to search page
                    search_url = site_config.search_url
                    await page.goto(search_url, wait_until="networkidle", timeout=60000)
                    
                    pages_crawled = 0
                    max_pages = max_pages or site_config.max_pages

                    while pages_crawled < max_pages:
                        print(f"  📄 Page {pages_crawled + 1}/{max_pages}")
                        
                        # Extract listing URLs from list page
                        listing_urls = await self.extractor.extract_listing_urls(page, site_config)
                        print(f"    Found {len(listing_urls)} listings")

                        for url in listing_urls:
                            try:
                                items_found += 1
                                result = await self.process_listing(page, url, site_config, crawl_log_id)
                                if result == "new":
                                    items_new += 1
                                elif result == "updated":
                                    items_updated += 1
                            except Exception as e:
                                errors.append(f"{url}: {str(e)}")
                                print(f"    ❌ Error processing {url}: {e}")

                        # Go to next page
                        pages_crawled += 1
                        if pages_crawled >= max_pages:
                            break

                        next_url = self.get_next_page_url(site_config, pages_crawled + 1)
                        if not next_url:
                            break

                        await page.goto(next_url, wait_until="networkidle", timeout=60000)
                        await asyncio.sleep(site_config.rate_limit_ms / 1000)

        except Exception as e:
            error_msg = str(e)
            errors.append(error_msg)
            print(f"❌ Crawl failed: {error_msg}")
            await self.supabase.update_crawl_log(crawl_log_id, {
                "status": "failed",
                "error_msg": error_msg,
                "completed_at": datetime.now(timezone.utc).isoformat(),
            })
            raise

        # Update crawl log
        status = "success" if not errors else "partial"
        await self.supabase.update_crawl_log(crawl_log_id, {
            "status": status,
            "items_found": items_found,
            "items_new": items_new,
            "items_updated": items_updated,
            "error_msg": "; ".join(errors) if errors else None,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        })

        print(f"✅ Completed {site_config.name}: {items_found} found, {items_new} new, {items_updated} updated")
        return {
            "site": site_key,
            "items_found": items_found,
            "items_new": items_new,
            "items_updated": items_updated,
            "errors": errors,
        }

    async def process_listing(self, page, url: str, site_config: SiteConfig, crawl_log_id: str) -> str:
        """Process a single listing URL."""
        # Navigate to detail page
        await page.goto(url, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(1)  # Let dynamic content load

        html = await page.content()
        
        # Save raw data
        raw_id = await self.supabase.save_raw_listing({
            "source_url": url,
            "source_name": site_config.key,
            "raw_html": html,
            "crawl_log_id": crawl_log_id,
        })

        # Extract structured data
        extracted = await self.extractor.extract(page, html, site_config)
        
        # Use AI parser only when critical fields are missing (price or address)
        needs_ai = (extracted.price_vnd is None) or (extracted.address is None) or (extracted.confidence < 0.7)
        if needs_ai:
            print(f"    🤖 Low confidence ({extracted.confidence}) or missing fields, using AI parser")
            ai_extracted = await self.parser.parse(html, site_config)
            extracted = self.merge_extractions(extracted, ai_extracted)

        # Geocode address → lat/lng
        if extracted.address and not (extracted.lat and extracted.lng):
            print(f"    📍 Geocoding: {extracted.address[:80]}...")
            lat, lng = await self.geocoder.geocode(extracted.address)
            if lat and lng:
                extracted.lat = lat
                extracted.lng = lng

        # Compute distance to BK if location available
        if extracted.lat and extracted.lng:
            extracted.distance_to_bk_m = int(self.geocoder.haversine_distance(
                extracted.lat, extracted.lng,
                self.settings.bk_lat, self.settings.bk_lng
            ))

        # Generate embedding (optional - needs API key)
        embedding = await self.embedder.embed(extracted)

        listing_data = extracted.to_db_dict()
        listing_data["embedding"] = embedding
        listing_data["source_url"] = url
        listing_data["source_name"] = site_config.key
        now = datetime.now(timezone.utc).isoformat()
        listing_data["crawled_at"] = now
        listing_data["expires_at"] = (datetime.now(timezone.utc) + timedelta(hours=36)).isoformat()

        # Upsert by source_url (same listing re-crawled → update instead of duplicate)
        existing = await self.supabase.get_listing_by_url(url)
        if existing:
            await self.supabase.update_listing(existing["id"], listing_data)
            return "updated"
        else:
            await self.supabase.insert_listing(listing_data)
            return "new"

    def merge_extractions(self, primary, secondary):
        """Merge two extractions, preferring primary for high-confidence fields."""
        # Simple merge - in practice, would be more sophisticated
        for field in secondary.model_fields:
            primary_val = getattr(primary, field)
            secondary_val = getattr(secondary, field)
            if primary_val is None and secondary_val is not None:
                setattr(primary, field, secondary_val)
        primary.confidence = max(primary.confidence, secondary.confidence * 0.8)
        return primary

    def get_next_page_url(self, site_config: SiteConfig, page_num: int) -> Optional[str]:
        """Generate next page URL."""
        if "{page}" in site_config.pagination:
            base = site_config.search_url.rstrip("/")
            pag = site_config.pagination.replace("{page}", str(page_num))
            if pag.startswith("?"):
                return base + pag
            elif pag.startswith("/"):
                return base + pag
        return None

    async def run_all(self, sites: Optional[list[str]] = None, max_pages: Optional[int] = None):
        """Crawl all configured sites."""
        sites = sites or list(self.sites_config.keys())
        results = []
        
        for site_key in sites:
            try:
                result = await self.crawl_site(site_key, max_pages)
                results.append(result)
            except Exception as e:
                print(f"❌ Failed to crawl {site_key}: {e}")
                results.append({"site": site_key, "error": str(e)})
        
        return results


async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="BkRoomFinder Crawler")
    parser.add_argument("--site", help="Specific site to crawl")
    parser.add_argument("--sites", help="Comma-separated list of sites")
    parser.add_argument("--max-pages", type=int, help="Max pages per site")
    parser.add_argument("--all", action="store_true", help="Crawl all sites")
    
    args = parser.parse_args()
    
    settings = CrawlerSettings()
    crawler = Crawler(settings)
    
    if args.site:
        await crawler.crawl_site(args.site, args.max_pages)
    elif args.sites:
        sites = [s.strip() for s in args.sites.split(",")]
        await crawler.run_all(sites, args.max_pages)
    elif args.all:
        await crawler.run_all(max_pages=args.max_pages)
    else:
        parser.print_help()


if __name__ == "__main__":
    asyncio.run(main())