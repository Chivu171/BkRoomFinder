# VISION — BkRoomFinder

> Vibecode Kit v6.0 — Vision Proposal (SCAN + RRI synthesis)
> Generated: 2026-08-07

---

## Vision Statement

> **BkRoomFinder** — Nền tảng tổng hợp AI giúp sinh viên Bách Khoa Hà Nội tìm phòng trọ nhanh chóng (5 phút thay vì 2h), với tìm kiếm bằng ngôn ngữ tự nhiên, bản đồ vị trí, và liên hệ trực tiếp với chủ trọ qua SDT. Không phải marketplace — chỉ là trợ lý tìm phòng thông minh.

---

## 1. System Architecture (Proposed)

```mermaid
graph TB
    subgraph "Data Ingestion Layer"
        A[Crawler (Python/Playwright)] -->|raw HTML| B[(raw_listings)]
        A -->|crawl_logs| C[(crawl_logs)]
    end

    subgraph "AI Processing Layer"
        A --> D[Extractor: CSS + Regex]
        D -->|low confidence| E[LLM Parser: OpenRouter]
        E --> F[Geocoder: Nominatim]
        E --> G[Embedder: text-embedding-3-small]
        D --> F
        D --> G
        D -->|structured data| H[(listings)]
    end

    subgraph "API Layer"
        I[Next.js API Route] -->|fetch active| H
        I -->|LLM parse query| J[OpenRouter/OpenAI]
        I -->|semantic rank| K[rankListings: 65% cosine + 35% distance]
        I -->|return paginated| L[Web UI]
    end

    subgraph "Presentation Layer"
        L --> M[SearchStage: NL input + quick suggestions]
        L --> N[FilterPanel: price, distance, district, amenities]
        L --> O[ListingCard: tel: link, favorite, detail]
        L --> P[MapPanel: Mapbox + BlueprintMap fallback]
        L --> Q[DetailModal: full info, report, copy]
    end

    subgraph "Client State (localStorage)"
        R[favorites] <-- bkroomfinder_favorites --> L
        S[reports] <-- bkroomfinder_reports --> L
    end

    style H fill:#e1f5fe
    style B fill:#fce4ec
    style C fill:#fce4ec
    style R fill:#fff3e0
    style S fill:#fff3e0
```

### Architecture Principles
1. **Crawler is the core** — web app is just a display layer
2. **Graceful degradation** — every external dependency is optional with fallback
3. **Monorepo** — shared types, supabase client, unified builds via Turborepo
4. **Config-driven** — all site selectors in YAML, easy to extend
5. **Zero-cost MVP** — all free tiers (Supabase, Vercel, Mapbox, OpenRouter)

---

## 2. User Flows

### Flow 1: Find Room (Primary)
```mermaid
sequenceDiagram
    participant U as User (SV BK)
    participant UI as Web App
    participant API as /api/search
    participant DB as Supabase

    U->>UI: Mở trang (localhost:3000)
    U->>UI: Nhập "phòng 3tr gần BK có điều hòa"
    UI->>API: POST /api/search {query, filters}
    API->>API: parseQuery (LLM + regex fallback)
    API->>API: getEmbedding (text-embedding-3-small)
    API->>DB: SELECT * FROM listings WHERE expires_at > NOW()
    API->>API: rankListings(65% semantic + 35% distance)
    API-->>UI: {listings[], total, query_parsed}
    UI->>UI: Render ListingCard[] (sorted, paginated client-side)
    UI->>UI: Render MapPanel (Mapbox OR BlueprintMap)
    U->>UI: Click vào phòng → DetailModal
    U->>UI: Nhấn nút SDT → tel: link
    U->>UI: Nhấn ❤️ để lưu (localStorage)
```

### Flow 2: Crawl New Data
```mermaid
sequenceDiagram
    participant Dev as Dev (local)
    participant C as Crawler
    participant PW as Playwright
    participant EX as Extractor
    participant AI as LLM Parser
    participant GC as Geocoder
    participant EM as Embedder
    participant DB as Supabase

    Dev->>C: python -m crawler.main --all --max-pages 3
    C->>PW: Launch headless browser
    loop For each site
        PW->>EX: Fetch HTML + extract
        EX->>AI: Low confidence → AI parse
        AI->>GC: Geocode address → lat/lng
        GC->>EM: Embedding
        EM->>DB: Upsert listing (by source_url)
        C->>DB: Update crawl_log
    end
    C-->>Dev: Summary report
```

### Flow 3: FB Group Crawl (special path)
```mermaid
sequenceDiagram
    participant C as FacebookCrawler
    participant PW as Playwright (headless)
    participant RC as RentalClassifier
    participant AI as LLM Parser
    participant DB as Supabase

    C->>PW: Load FB group (no login needed for public groups)
    C->>PW: Infinite scroll, expand "Xem thêm"
    PW->>RC: Filter posts (scoring heuristic)
    RC->>C: rental_posts + wanted_posts
    alt wanted_posts found
        C->>PW: Open each wanted post → scrape comments
        PW->>RC: Filter comments (price/address/phone regex)
        RC->>C: Rental offers in comments
    end
    C->>AI: Parse each post text (if missing fields)
    C->>DB: Upsert listings
```

---

## 3. Data Model

### Core Entities (MVP in use)

| Entity | Key Fields | Source |
|--------|-----------|--------|
| **listings** | id, source_url, source_name, title, price_vnd, area_m2, address, lat, lng, district, ward, distance_to_bk_m, walk_time_min, amenities[], images[], phones[], host_name, embedding, crawled_at, expires_at | Crawler |
| **raw_listings** | id, source_url, source_name, raw_html, raw_json, crawled_at, crawl_log_id | Crawler |
| **crawl_logs** | id, source_name, status, items_found, items_new, items_updated, error_msg, started_at, completed_at | Crawler |

### Not Used in MVP (but in schema/types)
- `cost_rules` — cost calculation rules (future feature)
- `users` — auth/profiles (not needed — localStorage)
- `total_monthly_cost_vnd`, `verified_score`, `scam_flags` — in DB schema but not displayed

### Supabase Query Patterns
```typescript
// Web API (route.ts) — fetch all active, rank client-side
const { data: allListings } = await supabase
  .from('listings')
  .select('*')
  .gt('expires_at', new Date().toISOString());

// Crawler — upsert by source_url
const existing = await self.supabase.get_listing_by_url(url);
if (existing) await self.supabase.update_listing(existing['id'], data);
else await self.supabase.insert_listing(data);
```

---

## 4. Technology Choices (Confirmed)

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Monorepo | Turborepo + pnpm 9 | Clean workspace, shared cache, fast builds |
| Web Framework | Next.js 14 (App Router) | SSR + API routes in one, `force-dynamic` for env vars |
| Styling | Tailwind CSS 3.4 | Utility-first, theme via CSS vars (blueprint aesthetic) |
| Map | Mapbox GL JS 3.6 + BlueprintMap SVG | Free tier for production, SVG fallback for dev/demo |
| Search API | Custom TypeScript ranking | More control than RPC, handles district fallback |
| Embeddings | text-embedding-3-small (1536 dim) | Cheap, good for bilingual Vietnamese |
| LLM Parse | OpenRouter free (gemma-4-26b) | $0 cost, fallback regex when rate-limited |
| Crawler | Playwright (headless Chromium) | Handles JS-rendered pages, FB groups |
| Geocoding | Nominatim (OpenStreetMap) | Free, good for Vietnam addresses |
| Database | Supabase (PostgreSQL + pgvector) | Free tier, built-in auth (unused), vector search |
| Testing | Vitest (web) + pytest (crawler) | Fast, TypeScript/Python native |

---

## 5. VISION: Key Design Principles

### 5.1. Graceful Degradation (everywhere)
| Dependency | Fallback When Missing |
|------------|----------------------|
| Mapbox token | BlueprintMap SVG (drafting sheet style) |
| OpenRouter key | Regex-only NL parsing |
| Embedding API | 0-vector → distance-only ranking |
| FB login | Crawl public groups without login; skip if blocked |
| Meeyland | Skip (Cloudflare blocked) |

### 5.2. Vietnamese-First Design
- All UI text in Vietnamese (SV BK audience)
- NL search parsing handles Vietnamese patterns: "2 triệu", "3tr5", "15m2", "gần BK", district names in Vietnamese
- Address parsing recognizes Vietnamese street names (40+ known streets around BK)
- Ward → district mapping for 40+ wards around BK

### 5.3. No Auth Philosophy
- Users identified by localStorage only
- Favorites stored in `bkroomfinder_favorites`
- Reports stored in `bkroomfinder_reports`
- No users table in DB (exists in schema but not used)

### 5.4. Data Freshness (36h TTL)
- Listings auto-expire via `expires_at` timestamp
- Crawler is manual (no cron) — runs on dev machine
- `expires_at = crawled_at + 36h`

### 5.5. Blueprint Aesthetic
- Color scheme: Navy (#003366), Gold (#FFC72C), Blueprint grid background
- Engineering drawing influence: DimensionLine component, BlueprintMap
- Typography: Space Grotesk (display), Inter (body)

---

## 6. Current MVP Status

| Sprint | Focus | Status |
|--------|-------|--------|
| S2 | Phongtro123 crawler + Meeyland + AI parse | ✅ Phongtro123 OK; Meeyland CF blocked |
| S3 | Embeddings + Semantic search + Ranking | ✅ Complete (65% + 35%) |
| S4 | Map UI + distance + listing detail + SDT | ✅ Complete |
| S5 | Search UI + filters + favorites + report | ✅ Complete |
| S6 | FB crawler + 100 listings + Landing + Deploy | ⚠️ FB OK, needs more data; Vercel deploy configured |

---

## 7. Next Steps (Post-MVP Vision)

| Phase | Feature | Description |
|-------|---------|-------------|
| **Phase 1** | PWA improvements | Manifest + service worker for installable experience |
| **Phase 2** | More data sources | Add Chotot, Batdongsan (currently in sites.yaml but untested) |
| **Phase 3** | Component tests | Vitest + React Testing Library for ListingCard, FilterPanel |
| **Phase 4** | E2E tests | Playwright E2E for full search flow |
| **Phase 5** | AI parse eval | 100 labeled samples per source, accuracy tracking |
| **Phase 6** | Debug cleanup | Remove `debug_*.html` writes, guard behind env flag |

---

*VISION proposal — pending approval for Blueprint phase*
*Vibecode Kit v6.0 — Vision generated: 2026-08-07*
