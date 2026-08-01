# PROJECT_XRAY.md — BkRoomFinder

> X-Ray Handover Document | Vibecode Kit v6.0
> Generated: 2026-08-01 | Status: Active Development (pre-MVP, S6)

---

## 1. Overview

**BkRoomFinder** — AI-powered room aggregator for Bách Khoa Hà Nội students.

- **Pain point**: SV BK mất 2-3h/ngày lướt FB groups + web để tìm phòng trọ; thông tin phân mảnh, giá không minh bạch.
- **Solution**: Crawl + AI parse tin đăng từ nhiều nguồn → 1 nơi; AI semantic search bằng tiếng Việt; map hiển thị vị trí + khoảng cách đến BK; SDT chủ trọ hiện trực tiếp.
- **Core**: Crawler + AI parse. **KHÔNG** marketplace — user tự liên hệ qua SDT.
- **Target**: SV BK + trường quanh khu (~3000-4000 tân SV BK/năm).
- **Value prop**: "Tìm phòng gần BK đúng tiêu chí, thấy SDT liên hệ ngay — 5 phút thay vì 2h."

**Current phase**: Sprint 6 (FB crawler + 100 listings + Landing + Deploy Vercel). Web UI hoàn thiện theo RRI. Cần thêm listings + deploy.

## 2. Quick Start

**Prereqs**: Node ≥ 20, pnpm ≥ 9, Python ≥ 3.11, tài khoản Supabase free.

```bash
# Web
pnpm install
cp .env.example apps/web/.env.local   # fill real values
pnpm web:dev                          # http://localhost:3000

# Crawler
cd apps/crawler
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
python -m crawler.main --site phongtro123
```

**Map**: không có `NEXT_PUBLIC_MAPBOX_TOKEN` → tự fallback sang `BlueprintMap` (SVG bản vẽ kỹ thuật). Web vẫn chạy được.

**Quy ước env** (lưu ý khác tên giữa 2 app):
- Web: `SUPABASE_ANON_KEY` / `SUPABASE_SERVICE_ROLE_KEY` + prefix `NEXT_PUBLIC_` cho client.
- Crawler: `SUPABASE_SERVICE_KEY` (không có `ROLE`).

## 3. Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                    MONOREPO (Turborepo + pnpm)                    │
│  apps/web (Next.js 14)  |  apps/crawler (Python/Playwright)      │
│  packages/shared-types  |  packages/supabase                     │
└──────────────────────────────┬───────────────────────────────────┘
                               │ (REST + service_role key)
                               ▼
┌──────────────────────────────────────────────────────────────────┐
│  SUPABASE (Free)                                                 │
│  PostgreSQL + pgvector                                           │
│  raw_listings → listings (embedding vector(1536), expires_at)    │
│  crawl_logs (monitoring mỗi lần crawl)                          │
└──────────────────────────────────────────────────────────────────┘
```

### Data Flow (crawl)

```
Nguồn (Phongtro123 / FB groups / ...)
  → Playwright headless (apps/crawler/browser.py, stealth + proxy optional)
  → extractor.py: CSS selector/regex → ExtractedListing (confidence 0-1)
  → NẾU thiếu price/address HOẶC confidence < 0.7 → parser.py (OpenRouter LLM)
  → geocoder.py: Nominatim (Hanoi bbox, rate 1 req/s) → lat/lng
  → haversine → distance_to_bk_m (BK center: 21.0026, 105.8445)
  → embedder.py: text-embedding-3-small → embedding vector(1536) [optional]
  → supabase_client.py: upsert listings (conflict on source_url) + raw_listings + crawl_logs
  → expires_at = now + 36h
```

### Data Flow (search)

```
UI (apps/web/src/app/page.tsx) nhập câu tiếng Việt
  → POST /api/search (route.ts)
  → parseQuery(): LLM (OpenRouter/OpenAI) → JSON filters; fallback regex keyword
  → normalizePriceFilters(): "triệu" → VND
  → getEmbedding(query) → vector 1536 (0-vector nếu lỗi)
  → Supabase: SELECT * listings WHERE expires_at > now
  → rankListings() JS-side: filter → score = 0.65*semantic + 0.35*distance
  → sort → paginate → response { listings, total, query_parsed, took_ms }
```

## 4. Key Components

### apps/web (Next.js 14, App Router, client-heavy)

| File | Vai trò |
|------|---------|
| `src/app/page.tsx` | Home: search (debounce 400ms), filters, sort, favorites, modal, map |
| `src/app/api/search/route.ts` | **Search API** — NL parse + embedding + filter + rank |
| `components/SearchStage.tsx` | Ô tìm kiếm + quick suggestions |
| `components/FilterPanel.tsx` | Filter chips: giá/≤1-3-5km/quận/tiện nghi, nút "Xóa bộ lọc" |
| `components/ListingCard.tsx` | Card phòng: giá, diện tích, distance, SDT `tel:`, nút tim |
| `components/DetailModal.tsx` | Chi tiết: ảnh, thông số, SDT, copy, lưu, mở tin gốc, báo cáo |
| `components/ReportModal.tsx` | Báo cáo → localStorage `bkroomfinder_reports` |
| `components/MapPanel.tsx` | Mapbox map + vòng tròn bán kính vàng; fallback BlueprintMap |
| `components/BlueprintMap.tsx` | Fallback map SVG blueprint (không cần token) |
| `components/TopBar.tsx` | Header, toggle "Phòng đã lưu" |
| `lib/constants.ts` | BK_CENTER, DISTRICTS, AMENITIES, PRICE/DISTANCE_OPTIONS, QUICK_SUGGESTIONS |
| `lib/utils.ts` | cn, formatPriceVND, formatDistance, debounce… |

### apps/crawler (Python, src layout)

| File | Vai trò |
|------|---------|
| `main.py` | CLI (`--site/--sites/--all/--max-pages`), pipeline crawl |
| `browser.py` | Playwright launch, stealth, proxy, anti-bot routing |
| `extractor.py` | Selector/regex extraction → `ExtractedListing` (pydantic) |
| `parser.py` | AI parse HTML + FB text (OpenRouter, retry 429) |
| `facebook.py` | Crawl FB groups (headless, filter rental post, regex extract) |
| `geocoder.py` | Nominatim geocode + haversine |
| `embedder.py` | Embedding (OpenAI/OpenRouter) |
| `supabase_client.py` | Upsert listings/raw/crawl_logs |
| `config/sites.yaml` | **Selector per-site** (Phongtro123/batdongsan/chotot/meeyland/fb_groups + default) |

### packages

- `shared-types/` — `Listing`, `SearchRequest/Response`, `MapLayer`, `BKBuilding`… dùng chung TS/UI.
- `supabase/` — client helpers (`createBrowserClient/createServerClient`, `upsertListing`, `searchListingsVector`) + `supabase/migrations/`.

## 5. API Reference

### POST `/api/search`

Body:
```json
{
  "query": "phòng 2tr gần BK có điều hòa",
  "filters": { "price_max": 2000000, "district": "Hai Bà Trưng", "amenities": ["điều hòa"] },
  "limit": 50, "offset": 0
}
```
Response:
```json
{
  "listings": [ { ...Listing, "similarity": 0.85 } ],
  "total": 10,
  "query_parsed": { "filters": { ... }, "confidence": 0.9 },
  "took_ms": 320
}
```
- `query` (string, required). User `filters` ghi đè filter parse từ NL.
- Không embedding được → trả vector 0 → ranking dựa 100% khoảng cách.
- Filter district: match `district` trực tiếp, fallback match trong `address`/`ward` → ward→district map (~40 phường) vì data crawl 85% null district.

### CLI crawler

```
python -m crawler.main --site phongtro123
python -m crawler.main --sites phongtro123,facebook_groups --max-pages 3
python -m crawler.main --all
```

## 6. Database Schema

Migration: `packages/supabase/supabase/migrations/001_initial_schema.sql` (chạy qua `supabase db push`).

| Table | Fields chính | Ghi chú |
|-------|--------------|---------|
| `raw_listings` | id, source_url (unique), source_name, raw_html, crawl_log_id | immutable |
| `listings` | id, source_url (unique), source_name, title, **price_vnd** (NOT NULL), area_m2, address, lat/lng, district, ward, distance_to_bk_m, amenities[], images[], phones[], embedding vector(1536), crawled_at, **expires_at** | RLS public read; upsert theo source_url |
| `crawl_logs` | id, source_name, status (success/partial/failed), items_found/new/updated, error_msg | monitoring |
| `cost_rules` / `users` | nằm trong migration nhưng **ngoài MVP** (bỏ khỏi scope RRI) | RLS + trigger updated_at |

⚠️ **Lưu ý**: field `total_monthly_cost_vnd`, `verified_score`, `scam_flags` còn trong schema nhưng KHÔNG dùng ở MVP. RPC `search_listings` còn field cũ → **search hiện tính filter + rank phía JS** (xem quyết định 2026-08-01).

## 7. Environment Variables

Xem [`.env.example`](.env.example). Bắt buộc tối thiểu để web chạy: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`. Toàn bộ còn lại optional (AI/Mapbox có fallback).

| Var | App | Bắt buộc? |
|-----|-----|-----------|
| `SUPABASE_URL` | web + crawler | ✅ |
| `SUPABASE_ANON_KEY` / `NEXT_PUBLIC_SUPABASE_ANON_KEY` | web | ✅ |
| `SUPABASE_SERVICE_ROLE_KEY` | web (server) | ✅ |
| `SUPABASE_SERVICE_KEY` | crawler | ✅ |
| `NEXT_PUBLIC_MAPBOX_TOKEN` | web | optional (fallback blueprint) |
| `OPENROUTER_API_KEY` / `_BASE_URL` / `_MODEL` | web + crawler | optional (fallback regex/custom extractor) |
| `OPENAI_API_KEY` | web + crawler | optional (nếu `LLM_PROVIDER=openai`) |
| `CRAWLER_PROXY_URL`, `CRAWLER_USER_AGENTS` | crawler | optional |

> ⚠️ Crawler `CrawlerSettings` đọc env `SUPABASE_SERVICE_KEY`, còn `.env.example` ghi `SUPABASE_SERVICE_ROLE_KEY` — 2 nơi khác tên. Khi tạo `.env` cho crawler dùng `SUPABASE_SERVICE_KEY`.

## 8. Build History (TIP Traceability)

| Ngày | Mô tả | Kết quả |
|------|-------|---------|
| 2025-07-31 | SCAN → RRI → VISION → BLUEPRINT | Bối cảnh + quyết định MVP (`PROJECT_CONTEXT.md`) |
| 2026-08-01 | S2: Extractor Phongtro123 + AI parse fallback | ✅ Phongtro123 crawl OK (~20 listings) |
| 2026-08-01 | S3: Embeddings + semantic search API + ranking | ✅ OpenRouter embeddings + search API hoạt động |
| 2026-08-01 | S4: Map UI + distance + detail modal + SDT | ✅ Card có SDT `tel:`, detail, report, map fallback |
| 2026-08-01 | S5: Search UI + filters + favorites + report | ✅ Quick suggestions, filter panel, sort, localStorage |
| 2026-08-01 | S6: FB group crawler (headless, 2 groups) | ✅ Crawl bài + comment cho thuê; cần thêm listings |
| 2026-08-01 | X-Ray handover (doc này) | README + PROJECT_XRAY + fix 1 TS error |

## 9. Requirements Traceability (RRI)

| REQ | Mô tả | Implement |
|-----|-------|-----------|
| R1 | Tìm bằng ngôn ngữ tự nhiên | `api/search/route.ts` parseQuery (LLM + regex fallback) |
| R2 | Filter giá (chỉ tiền thuê) | FilterPanel + rankListings `price_max` |
| R3 | Khoảng cách đến BK | Geocode + haversine + MapPanel vòng tròn + `max_distance_to_bk_m` |
| R4 | Lọc quận (HBT, Đống Đa, Hoàng Mai…) | FilterPanel + ward→district map |
| R5 | Tiện nghi (điều hòa bắt buộc…) | extractor/parser normalize amenities + filter |
| R6 | SDT chủ trọ trực tiếp | `tel:` link trong card + detail modal |
| R7 | Lưu phòng yêu thích (không auth) | localStorage `bkroomfinder_favorites` |
| R8 | Báo cáo tin sai/cũ | localStorage `bkroomfinder_reports` |
| R9 | Crawl nhiều nguồn về 1 chỗ | crawler (Phongtro123 + FB; Meeyland chặn) |
| R10 | Map hiển thị vị trí | Mapbox + BlueprintMap fallback |

**Không làm MVP** (đã xác nhận): total cost calculator, dedup theo SDT, verified/scam score, notify phòng mới, auth/users.

## 10. Deployment

- **Web**: Vercel (free) — build `next build`, env từ dashboard (các var `NEXT_PUBLIC_*` + server var).
- **DB**: Supabase free (đã có project; chạy migration).
- **Crawler**: thủ công trên máy cá nhân (không server/cron). Mục tiêu ~100 listings trước khi ra MVP.
- Chi phí: **$0/tháng** toàn bộ.

## 11. Common Tasks

| Task | Làm gì |
|------|--------|
| **Thêm nguồn crawl** | `config/sites.yaml` thêm selectors → viết extractor nếu cần → chạy `--site <key>` |
| **Thêm FB group** | Thêm URL vào `sites.yaml` → `facebook_groups` |
| **Sửa ranking search** | `apps/web/src/app/api/search/route.ts` → `rankListings()` (blend semantic/distance) |
| **Fix parse bug** | Check `raw_listings` → sửa selector/parser → re-crawl |
| **Đổi LLM model** | `OPENROUTER_MODEL` (free: `google/gemma-4-26b-a4b-it:free`) |
| **Thêm tiện nghi/quận** | `apps/web/src/lib/constants.ts` + `extractor.py`/`parser.py` normalize list |
| **Refresh data** | Crawl lại → upsert theo `source_url`, `expires_at` tự gia hạn 36h |

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân / Fix |
|-------------|-------------------|
| Search trả lỗi `Missing Supabase environment variables` | Thiếu env; `.env.local` web hoặc biến server chưa set |
| Map hiện bản đồ "bản vẽ kỹ thuật" | Chưa có `NEXT_PUBLIC_MAPBOX_TOKEN` — đây là fallback bình thường |
| Search không có kết quả semantic (rank theo khoảng cách) | Embedding trả vector 0 (thiếu key / API lỗi) — check `took_ms`, logs |
| Crawler Meeyland fail | Cloudflare chặn (08/2026) — bỏ qua, dùng nguồn khác |
| FB crawler không có bài | FB có thể yêu cầu login/captcha → bỏ qua FB, crawl web |
| `429` rate limit AI parse | parser retry 3 lần với backoff 10/20/30s; hoặc đổi model |
| Crawler báo lỗi key không đúng | Dùng `SUPABASE_SERVICE_KEY` (crawler), không phải `SUPABASE_SERVICE_ROLE_KEY` |
| Debug HTML bị ghi ra | `extractor.py` tự lưu `debug_<site>.html` — không phải lỗi |

## 13. Future Improvements

- Thêm nguồn: sửa Meeyland (bypass CF / sitemap), thêm batdongsan/chotot config
- Bổ sung data → 100+ listings, thêm ~3-5 FB groups
- Landing page + deploy Vercel (S6 còn lại)
- Cải thiện ward→district map đầy đủ hơn; sạch district phía crawler (giảm 85% null)
- Re-enable pgvector `search_listings` RPC khi schema sạch; dùng DB index ivfflat cho scale
- Eval set AI parse accuracy (100 label/source) — hiện chưa có test
- Tests: hiện chưa có (pytest/Vitest đã config nhưng chưa viết)
- Cân nhắc: dedup, verified score, notify (đều ngoài MVP hiện tại)

## Code Health

| Indicator | Status |
|-----------|--------|
| TypeScript (web) | ✅ 0 errors (`tsc --noEmit`) |
| ESLint | ⚠️ config có (`eslint-config-next`), chưa chạy trong X-Ray |
| Tests | ❌ Chưa có (cả pytest lẫn Vitest) |
| Debug console.log / debug HTML | ⚠️ Crawler còn `print` debug + `debug_*.html` file (có .gitignore) |
| .gitignore | ✅ (thêm mới — chưa commit; .env/node_modules/venv/.next bị loại) |
| Secrets | ✅ env không commit; ⚠️ **repo chưa `git init`** — tạo remote cẩn thận |
| TODO critical | Không thấy |

**Recommendation**: trước khi public, git init + commit cẩn thận (bỏ `.env*`, `node_modules`, `venv`, `.next`, `debug_*.html`), viết test tối thiểu cho extractor + search route, chạy `next build` xác nhận deploy.

---

*X-Ray handover generated by Vibecode Kit v6.0 | 2026-08-01*
