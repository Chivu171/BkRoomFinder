# BLUEPRINT & CONTRACT — BkRoomFinder

> Vibecode Kit v6.0 — Blueprint + Contract
> Generated: 2026-08-07
> Based on: SCAN, RRI, VISION

---

## BLUEPRINT

### 1. System Overview

BkRoomFinder is a **monorepo** with two applications:
- **apps/web** — Next.js 14 web frontend (search, map, listing UI)
- **apps/crawler** — Python Playwright crawler (FB groups + web sources)

Plus two shared packages:
- **packages/shared-types** — TypeScript interfaces
- **packages/supabase** — Supabase client + migrations

### 2. Component Architecture (Web)

```
apps/web/
├── src/
│   ├── app/                          # Next.js App Router
│   │   ├── layout.tsx                # Root layout (font, metadata, providers)
│   │   ├── page.tsx                  # HomePage (main search + results)
│   │   └── api/
│   │       └── search/
│   │           └── route.ts          # POST /api/search (search API)
│   ├── components/
│   │   ├── TopBar.tsx                # Header with wordmark + favorites toggle
│   │   ├── SearchStage.tsx           # Search input + quick suggestions + filter toggle
│   │   ├── FilterPanel.tsx           # Price, distance, district, amenities filters
│   │   ├── ListingCard.tsx           # Card with image, price, distance, phone tel: link
│   │   ├── MapPanel.tsx              # Mapbox map (or BlueprintMap fallback)
│   │   ├── BlueprintMap.tsx          # SVG fallback map (no token needed)
│   │   ├── DetailModal.tsx           # Full listing detail modal
│   │   ├── ReportModal.tsx           # Report listing modal (localStorage)
│   │   └── DimensionLine.tsx         # Engineering dimension line (distance/walk time)
│   ├── lib/
│   │   ├── constants.ts              # BK_CENTER, DISTRICTS, AMENITIES, filters
│   │   ├── search-utils.ts           # Pure TS: parseQueryRegex, rankListings, cosineSim
│   │   ├── utils.ts                  # formatPriceVND, formatDistance, debounce, etc.
│   │   └── amenities.tsx             # Amenity icons + helpers
│   └── __tests__/
│       └── search-utils.test.ts      # Vitest tests
```

### 3. Component Architecture (Crawler)

```
apps/crawler/
├── src/
│   └── crawler/
│       ├── __init__.py
│       ├── main.py                   # CLI entry, Crawler orchestrator class
│       ├── config.py                 # SiteConfig dataclass, YAML loader
│       ├── browser.py                # BrowserManager (Playwright + Crawler4AI)
│       ├── extractor.py              # ListingExtractor (CSS selectors + regex)
│       ├── parser.py                 # AIParser (OpenRouter LLM fallback)
│       ├── facebook.py               # FacebookCrawler (scoring + comment harvesting)
│       ├── geocoder.py               # Nominatim geocoder + Haversine
│       ├── embedder.py               # OpenAI/OpenRouter embeddings
│       └── supabase_client.py        # SupabaseCrawlerClient (upsert, logs)
├── config/
│   └── sites.yaml                    # Site selectors (5 sites)
├── scripts/
│   └── export_fb_cookies.py          # FB session export utility
├── tests/
│   ├── test_extractor.py            # 49 tests
│   └── test_facebook.py             # 25 tests
├── pyproject.toml
└── requirements.txt
```

### 4. Data Flow

#### 4.1 Crawl Flow
```
1. CLI: python -m crawler.main --all --max-pages 3
2. Load sites.yaml → SiteConfig objects
3. For each site:
   a. BrowserManager.get_context() → Playwright browser context
   b. For web sites (phongtro123, etc.):
      - Navigate to search_url
      - Extract listing URLs (list_selector)
      - For each URL:
        - Fetch HTML → save to raw_listings
        - Extract structured data (extractor.py)
        - If confidence < 0.7 or missing fields → AI parse (parser.py)
        - Geocode address → lat/lng (geocoder.py)
        - Compute distance to BK (Haversine)
        - Generate embedding (embedder.py)
        - Upsert to listings table
   c. For facebook_groups:
      - FacebookCrawler.crawl_groups()
      - Extract posts via infinite scroll
      - Score posts (rental detection heuristic)
      - Harvest rental offers from wanted-post comments
      - For each rental post/comment:
        - Regex extract (fast path)
        - AI parse if missing price/address/area
        - Geocode, embed, upsert
4. Update crawl_logs table
```

#### 4.2 Search Flow
```
1. User types in SearchStage → debounced 400ms → onSubmit
2. POST /api/search { query, filters, limit, offset }
3. In route.ts:
   a. parseQuery(query) — LLM (OpenRouter) with regex fallback
   b. getEmbedding(query) — text-embedding-3-small
   c. Fetch all active listings from Supabase (expires_at > NOW)
   d. rankListings(listings, mergedFilters, queryEmbedding)
      - Filter: price, area, district, distance, amenities
      - Score: 65% cosine similarity + 35% distance score
      - Sort by score descending
   e. Paginate: slice(offset, offset + limit)
4. Return { listings, total, query_parsed, took_ms }
5. Web UI renders:
   - ListingCard[] (sorted)
   - MapPanel (Mapbox or BlueprintMap)
   - Sidebar: filters, sort options
```

### 5. Database Schema (MVP-relevant fields)

```sql
-- Core table for display
listings (
  id UUID PRIMARY KEY,
  source_url TEXT UNIQUE,
  source_name TEXT,            -- "phongtro123" | "facebook_groups"
  title TEXT,
  price_vnd BIGINT,            -- nullable (FB may not have price)
  area_m2 NUMERIC(6,2),
  address TEXT,
  lat/lng NUMERIC,             -- for map + distance
  district TEXT,               -- nullable (85% null, fallback to ward map)
  ward TEXT,
  distance_to_bk_m INTEGER,    -- Haversine from BK center
  walk_time_min INTEGER,
  amenities TEXT[],            -- ["điều hòa", "wifi", ...]
  images TEXT[],
  phones TEXT[],               -- for tel: links
  host_name TEXT,
  embedding VECTOR(1536),      -- for semantic search
  crawled_at TIMESTAMPTZ,
  expires_at TIMESTAMPTZ,      -- crawled_at + 36h
)

-- Raw crawl data (for re-processing)
raw_listings (
  id UUID PRIMARY KEY,
  source_url TEXT UNIQUE,
  source_name TEXT,
  raw_html TEXT,
  raw_json JSONB,
  crawled_at TIMESTAMPTZ,
  crawl_log_id UUID REFERENCES crawl_logs,
)

-- Monitoring
crawl_logs (
  id UUID PRIMARY KEY,
  source_name TEXT,
  status TEXT,                 -- "success" | "partial" | "failed"
  items_found INTEGER,
  items_new INTEGER,
  items_updated INTEGER,
  error_msg TEXT,
  started_at/completed_at TIMESTAMPTZ,
)
```

### 6. API Contract

#### POST /api/search
**Request:**
```json
{
  "query": "phòng 3tr gần BK có điều hòa",
  "filters": {
    "price_max": 3000000,
    "max_distance_to_bk_m": 3000,
    "district": "Đống Đa",
    "amenities": ["điều hòa"]
  },
  "limit": 50,
  "offset": 0
}
```

**Response:**
```json
{
  "listings": [
    {
      "id": "uuid",
      "source_url": "https://...",
      "source_name": "phongtro123",
      "title": "Phòng trọ gần BK, full nội thất",
      "price_vnd": 3000000,
      "area_m2": 20,
      "address": "123 Đường X, Đống Đa, Hà Nội",
      "lat": 21.0,
      "lng": 105.8,
      "distance_to_bk_m": 500,
      "walk_time_min": 6,
      "amenities": ["điều hòa", "wifi"],
      "images": ["https://..."],
      "phones": ["0912345678"],
      "host_name": "Anh Nam",
      "crawled_at": "2026-08-07T10:00:00Z",
      "expires_at": "2026-08-08T22:00:00Z"
    }
  ],
  "total": 25,
  "query_parsed": {
    "filters": { "price_max": 3000000 },
    "confidence": 0.9,
    "intent": "search"
  },
  "took_ms": 1247
}
```

---

## CONTRACT

### Deliverables

| # | Deliverable | Module | Status |
|---|-------------|--------|--------|
| 1 | Web search UI with NL input | web | ✅ DONE |
| 2 | Search API (POST /api/search) | web/api | ✅ DONE |
| 3 | Listing cards with phone tel: links | web/components | ✅ DONE |
| 4 | Map with Mapbox + BlueprintMap fallback | web/components | ✅ DONE |
| 5 | Detail modal + report modal | web/components | ✅ DONE |
| 6 | Favorites via localStorage | web | ✅ DONE |
| 7 | Filter panel (price, distance, district, amenities) | web/components | ✅ DONE |
| 8 | Phongtro123 crawler | crawler | ✅ DONE |
| 9 | Facebook Groups crawler | crawler | ✅ DONE |
| 10 | Meeyland crawler | crawler | ❌ BLOCKED (Cloudflare) |

### Tests

| # | Test Suite | Framework | Status |
|---|-----------|-----------|--------|
| 1 | Crawler extractor regex | pytest | ✅ 49 tests |
| 2 | Facebook crawler scoring | pytest | ✅ 25 tests |
| 3 | Search utils (ranking, parsing) | Vitest | ✅ 39 tests |

### Scope Exclusions (Not in Contract)

| Item | Reason |
|------|--------|
| Auth / Login | localStorage only — no users table usage |
| Total cost calculator | MVP shows rent only |
| Verified/scam scoring | Deferred |
| Meeyland fix | Cloudflare blocked, skip |
| PWA manifest | Optional enhancement |
| E2E tests | Future phase |
| Component tests | Future phase |
| AI parse accuracy eval | Future phase |

### Acceptance Criteria (Gherkin)

```gherkin
Feature: Search
  Scenario: User searches for room near BK
    Given a user enters "phòng 3tr gần BK có điều hòa"
    When they submit the search
    Then results show listings ≤ 3M VND, with "điều hòa" amenity
    And results are ranked by proximity to BK
    And listings > 36h old are excluded
    And SDT phone numbers are visible as tel: links

  Scenario: No Mapbox token
    Given NEXT_PUBLIC_MAPBOX_TOKEN is not set
    When user performs a search
    Then BlueprintMap SVG renders instead of Mapbox
    And map shows BK center with radius rings

  Scenario: OpenRouter rate limited
    Given OpenRouter returns 429
    When user searches
    Then search falls back to regex parsing
    And embedding falls back to 0-vector (distance-only ranking)

  Scenario: FB group blocked
    Given a FB group returns anti-bot challenge
    When crawling
    Then that group is skipped
    And remaining groups + web sources continue
```

---

## TASK GRAPH (TIPs)

### Existing TIPs
| TIP | Description | Status |
|-----|-------------|--------|
| TIP-001 | FB crawler anti-bot detection & retry logic tests | ✅ Written |
| TIP-002 | Search API ranking & parsing tests | ✅ Written |

### New TIPs (Proposed for next phase)
| TIP | Module | Priority | Description |
|-----|--------|----------|-------------|
| TIP-003 | web | P1 | Component tests (ListingCard, FilterPanel, MapPanel) |
| TIP-004 | crawler | P1 | Remove/flag debug `debug_*.html` writes in extractor.py |
| TIP-005 | shared-types | P2 | Prune or align shared-types to MVP scope |
| TIP-006 | web | P1 | E2E Playwright tests for search flow |
| TIP-007 | crawler | P2 | Add "đỗ xe" to amenity keywords |
| TIP-008 | web | P2 | Add "Hoàn Kiếm" to district list |

---

*Blueprint approved → Contract locked*
*Vibecode Kit v6.0 — Blueprint generated: 2026-08-07*
