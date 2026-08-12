# PROJECT_XRAY.md — BkRoomFinder

> X-Ray Handover Document | Vibecode Kit v6.0
> Generated: 2026-08-01 | Cập nhật: 2026-08-10 | Status: Active Development (FB comment harvest + ảnh default + fix ảnh 403)
> Hợp nhất: PROJECT_CONTEXT.md (cũ) + PROJECT_XRAY.md (cũ) + 3 doc session 2026-08-10.

---

## 1. Overview

**BkRoomFinder** — AI-powered room aggregator for Bách Khoa Hà Nội students.

- **Pain point**: SV BK mất 2-3h/ngày lướt FB groups + web để tìm phòng trọ; thông tin phân mảnh, giá không minh bạch.
- **Solution**: Crawl + AI parse tin đăng từ nhiều nguồn → 1 nơi; AI semantic search tiếng Việt; map vị trí + khoảng cách đến BK; SDT chủ trọ hiện trực tiếp.
- **Core**: Crawler + AI parse. **KHÔNG** marketplace — user tự liên hệ SĐT.
- **Target**: SV BK + trường quanh khu (~3000-4000 tân SV BK/năm).
- **Value prop**: "Tìm phòng gần BK đúng tiêu chí, thấy SDT liên hệ ngay — 5 phút thay vì 2h."

**Current phase**: Sprint 6 (FB crawler + 100 listings + Landing + Deploy Vercel). Feature FB comment harvest + ảnh default + fix ảnh 403 hoàn tất (2026-08-10). Cần thêm listings + deploy.

### Pain Killers (MVP)
- **Crawl nhiều nguồn về 1 chỗ**: FB groups + Phongtro123 + Meeyland → dữ liệu chuẩn hóa
- **AI Semantic Search**: "phòng 2tr gần BK có điều hòa" → parse → filter → rank
- **AI trích địa chỉ + geocode free** → marker chính xác trên map
- **SDT chủ trọ hiện trực tiếp** → user gọi ngay
- **Nút báo cáo** listing sai/cũ (local); **Lưu phòng yêu thích** (localStorage, không auth)

### Top Filters (từ RRI)
1. **Giá thuê** (chỉ tiền thuê — không tính điện/nước) 2. **Khoảng cách đến BK** 3. **Có điều hòa** (must-have) 4. **Khu vực**: HBT, Đống Đa, Hoàng Mai

### Không làm ở MVP (đã xác nhận RRI)
- ❌ Total cost calculator | ❌ Dedup SĐT thuần túy (thay bằng <phone, fingerprint>) | ❌ Verified/scam score | ❌ Notify phòng mới | ❌ Auth/đăng nhập

---

## 2. Quick Start

**Prereqs**: Node ≥ 20, pnpm ≥ 9, Python ≥ 3.11, tài khoản Supabase free.

```bash
# Web
pnpm install && cp .env.example apps/web/.env.local && pnpm web:dev   # http://localhost:3000

# Crawler
cd apps/crawler && python -m venv venv && source venv/bin/activate
pip install -r requirements.txt && playwright install chromium
venv/bin/python -u -m crawler.main --site phongtro123   # bắt buộc -u để flush log nền
```

**Map**: thiếu `NEXT_PUBLIC_MAPBOX_TOKEN` → tự fallback `BlueprintMap` (SVG blueprint).

**Quy ước env** (khác tên giữa 2 app):
- Web: `SUPABASE_ANON_KEY` / `SUPABASE_SERVICE_ROLE_KEY`, client thêm prefix `NEXT_PUBLIC_`.
- Crawler: `SUPABASE_SERVICE_KEY` (không có `ROLE`).

### Tests
```bash
apps/crawler/venv/bin/python -m pytest apps/crawler/tests   # 101 pass
pnpm --filter web exec vitest run                            # 39 pass
pnpm --filter web build                                      # build OK
```

---

## 3. Architecture

```
┌─ apps/web (Next.js 14) ────────────────┐
│  page.tsx → SearchStage → Card/Modal   │
│  lib/search-utils → api/search (server)│
└─────────────────────┬──────────────────┘
                      ▼
   SUPABASE (Postgres + pgvector): listings, raw_listings, crawl_logs
                      ▲
┌─ apps/crawler (Python + Playwright) ───┐
│  main.py → facebook.py / extractor.py  │
│  parser.py → geocoder.py → embedder.py │
└────────────────────────────────────────┘
```

### Data Flow (crawl)
```
Nguồn (Phongtro123 / FB groups / ...)
  → browser.py (Playwright headless, stealth + proxy optional)
  → extractor.py: selector/regex → ExtractedListing (confidence 0-1)
  → thiếu price/address HOẶC confidence < 0.7 → parser.py (OpenRouter LLM)
  → geocoder.py: Nominatim (Hanoi bbox, 1 req/s) → lat/lng → haversine → distance_to_bk_m (BK: 21.0026,105.8445)
  → embedder.py: embedding vector(1536) [optional]
  → supabase_client.py: upsert listings (conflict source_url) + raw_listings + crawl_logs
  → expires_at = now + 36h
```

### Data Flow (search)
```
UI nhập câu tiếng Việt → POST /api/search
  → parseQuery (LLM → JSON filters; fallback regex) → normalizePriceFilters ("triệu"→VND)
  → getEmbedding (0-vector nếu lỗi) → SELECT listings WHERE expires_at > now
  → rankListings JS: score = 0.65*semantic + 0.35*distance → sort → paginate
```

### FB Comment Harvest (facebook.py)
```
Wanted post ("kiếm phòng", "cần tìm phòng"...) — _is_wanted_post (39 cụm keyword, chỉ cho bài FAIL rental test)
  → _extract_wanted_post_comments (mở bài, harvest song song fb_harvest_parallel=3)
  → _harvest_post_comments (scroll + "Xem thêm bình luận") → _is_rental_comment (giá/địa chỉ/SĐT)
  → ảnh comment qua _collect_article_images (giữ URL đầy đủ kèm signature)
  → dedup _offer_key = (phone, fingerprint); fingerprint bỏ SĐT, giữ giá/diện tích/địa chỉ
  → AI gate: chỉ gọi LLM khi có SĐT thiếu địa chỉ → 1 comment offer = 1 listing (permalink = source_url)
```

---

## 4. Key Components

### apps/web (Next.js 14, App Router, client-heavy)

| File | Vai trò |
|------|---------|
| `src/app/page.tsx` | Home: search (debounce 400ms), filters, sort, favorites, modal, map |
| `src/app/api/search/route.ts` | **Search API** — NL parse + embedding + filter + rank |
| `components/SearchStage.tsx` | Ô tìm kiếm + quick suggestions |
| `components/FilterPanel.tsx` | Filter chips: giá/≤1-3-5km/quận/tiện nghi, "Xóa bộ lọc" |
| `components/ListingCard.tsx` | Card: giá, diện tích, distance, SDT `tel:`, tim; ảnh `images[0] ?? DEFAULT_IMG` + `onError` |
| `components/DetailModal.tsx` | Chi tiết: ảnh (luôn hiện + fallback), thông số, SDT, copy, lưu, tin gốc, report |
| `components/ReportModal.tsx` | Báo cáo → localStorage `bkroomfinder_reports` |
| `components/MapPanel.tsx` / `BlueprintMap.tsx` | Mapbox + vòng tròn bán kính; fallback SVG blueprint |
| `components/TopBar.tsx` | Header, toggle "Phòng đã lưu" |
| `lib/constants.ts` | BK_CENTER, DISTRICTS, AMENITIES, PRICE/DISTANCE_OPTIONS, QUICK_SUGGESTIONS, **DEFAULT_IMG** |
| `lib/search-utils.ts` | Parse query + rank listing |
| `public/room-placeholder.jpg` | Ảnh phòng trọ stock (1200x800, 256KB) — fallback listing thiếu ảnh |

### apps/crawler (Python, src layout)

| File | Vai trò |
|------|---------|
| `main.py` | CLI (`--site/--sites/--all/--max-pages`), pipeline, config `fb_*` |
| `browser.py` | Playwright launch, stealth, proxy, anti-bot routing |
| `extractor.py` | Selector/regex → `ExtractedListing` (pydantic) |
| `parser.py` | AI parse HTML + FB text (OpenRouter, retry 429); **guard `isinstance(data, dict)`** |
| `facebook.py` | Crawl FB groups + **comment harvest** + wanted detection (39 keyword) + ảnh FB (giữ signature) |
| `geocoder.py` / `embedder.py` / `supabase_client.py` | Nominatim+haversine / embedding / upsert |
| `config/sites.yaml` | Selector per-site (Phongtro123/batdongsan/chotot/meeyland/fb_groups + default) |

### facebook.py — hàm chính (feature 2026-08-10)
- `_extract_wanted_post_comments()` / `_harvest_post_comments()` — harvest comment song song + thu ảnh comment
- `_is_rental_comment()` — comment có giá/địa chỉ/SĐT → offer
- `_offer_fingerprint()` / `_offer_key()` — dedup `(phone, fingerprint)`: cùng SĐT khác phòng = khác listing
- `_collect_article_images()` — thu ảnh FB, **giữ URL đầy đủ kèm signature** (không strip query)
- `_is_wanted_post()` — nhận diện wanted, 39 cụm keyword

### packages
- `shared-types/` — `Listing`, `SearchRequest/Response`, `MapLayer`, `BKBuilding`…
- `supabase/` — client helpers + `supabase/migrations/`

---

## 5. API Reference

### POST `/api/search`
```json
{ "query": "phòng 2tr gần BK có điều hòa",
  "filters": { "price_max": 2000000, "district": "Hai Bà Trưng", "amenities": ["điều hòa"] },
  "limit": 50, "offset": 0 }
```
```json
{ "listings": [{ "...Listing": "", "similarity": 0.85 }], "total": 10,
  "query_parsed": { "filters": {}, "confidence": 0.9 }, "took_ms": 320 }
```
- `query` required; user filters ghi đè filter NL. Không embedding → vector 0 → rank 100% distance.
- District: match `district` → fallback trong `address`/`ward` → ward→district map (~40 phường) vì 85% null.

### CLI crawler
```bash
venv/bin/python -u -m crawler.main --site phongtro123
venv/bin/python -u -m crawler.main --sites phongtro123,facebook_groups --max-pages 3
venv/bin/python -u -m crawler.main --all
```

---

## 6. Database Schema

Migration: `packages/supabase/supabase/migrations/` (001_initial_schema, 002: `price_vnd` NULL).

| Table | Fields chính | Ghi chú |
|-------|--------------|---------|
| `raw_listings` | id, source_url (unique), source_name, raw_html, crawl_log_id | immutable |
| `listings` | id, source_url (unique), source_name, title, **price_vnd** (NULL được), area_m2, address, lat/lng, district, ward, distance_to_bk_m, amenities[], images[], phones[], embedding vector(1536), crawled_at, **expires_at** | RLS public read; upsert theo source_url |
| `crawl_logs` | id, source_name, status, items_found/new/updated, error_msg | monitoring |
| `cost_rules`/`users` | trong migration nhưng **ngoài MVP** | RLS + trigger updated_at |

⚠️ `total_monthly_cost_vnd`, `verified_score`, `scam_flags` còn trong schema nhưng KHÔNG dùng. RPC `search_listings` còn field cũ → **rank/filter phía JS** (quyết định 2026-08-01).

**Thực trạng DB (2026-08-10)**: 30 FB listings — 11 có ảnh, 19 không (nhận ảnh default ở UI).

---

## 7. Environment Variables

Xem [`.env.example`](.env.example). Bắt buộc tối thiểu web: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`; còn lại optional (AI/Mapbox có fallback).

| Var | App | Bắt buộc? |
|-----|-----|-----------|
| `SUPABASE_URL` | web + crawler | ✅ |
| `SUPABASE_ANON_KEY` / `NEXT_PUBLIC_SUPABASE_ANON_KEY` | web | ✅ |
| `SUPABASE_SERVICE_ROLE_KEY` | web (server) | ✅ |
| `SUPABASE_SERVICE_KEY` | crawler | ✅ |
| `NEXT_PUBLIC_MAPBOX_TOKEN` | web | optional (fallback blueprint) |
| `OPENROUTER_API_KEY` / `_BASE_URL` / `_MODEL` | web + crawler | optional (fallback regex) |
| `OPENAI_API_KEY` | web + crawler | optional (nếu `LLM_PROVIDER=openai`) |
| `CRAWLER_PROXY_URL`, `CRAWLER_USER_AGENTS` | crawler | optional |
| `fb_max_wanted_posts=30`, `fb_max_offers_per_post=40`, `fb_harvest_parallel=3`, `fb_harvest_budget_sec=600`, `fb_use_ai_for_comments=True` | crawler (CrawlerSettings) | default |

> ⚠️ Crawler đọc `SUPABASE_SERVICE_KEY`; `.env.example` ghi `SUPABASE_SERVICE_ROLE_KEY` — khác tên, dùng `SERVICE_KEY` cho crawler.
> 🔴 **OpenRouter hết credit → embedding 402** — search vector tạm tắt.

---

## 8. Build History (TIP Traceability)

| Ngày | Feature | Files | Kết quả |
|------|---------|-------|---------|
| 2025-07-31 | SCAN → RRI → VISION → BLUEPRINT | — | Bối cảnh + quyết định MVP |
| 2026-08-01 | S2: Extractor Phongtro123 + AI parse fallback | `extractor.py` | ✅ ~20 listings |
| 2026-08-01 | S3: Embeddings + semantic search + ranking | `api/search` | ✅ Hoạt động |
| 2026-08-01 | S4: Map + distance + detail modal + SDT | web components | ✅ |
| 2026-08-01 | S5: Search UI + filters + favorites + report | web components | ✅ |
| 2026-08-01 | S6: FB group crawler (headless, 2 groups) | `facebook.py` | ✅ Bài + comment cho thuê |
| 2026-08-01 | X-Ray handover | — | README + PROJECT_XRAY + fix 1 TS error |
| 2026-08-05 | TIP-001 | `facebook.py`, `browser.py` | Anti-bot + retry |
| 2026-08-05 | TIP-002 | `search-utils.ts` | Search rank + price parse |
| 2026-08-07 | Comment harvest | `facebook.py`, `main.py` | Khai thác comment offer |
| 2026-08-10 | Keyword wanted +13 (tổng 39) | `facebook.py` | "kiếm phòng" == "cần tìm phòng" |
| 2026-08-10 | Fix AI parser `'list' object...` | `parser.py` | Guard `isinstance(dict)` |
| 2026-08-10 | Ảnh default | `public/`, `constants.ts`, `ListingCard`, `DetailModal` | UX listing thiếu ảnh |
| 2026-08-10 | Fix ảnh 403 (Option B) | `facebook.py`, `ListingCard`, `DetailModal` | Giữ signature + thu ảnh comment + `onError` |
| 2026-08-10 | Merge docs → PROJECT_XRAY.md chuẩn | — | Xóa CONTEXT + 3 doc session dated |

---

## 9. Requirements Traceability (RRI + Session)

| REQ | Mô tả | Implement |
|-----|-------|-----------|
| R1 | Tìm bằng ngôn ngữ tự nhiên | `api/search/route.ts` parseQuery (LLM + regex) |
| R2 | Filter giá (chỉ tiền thuê) | FilterPanel + `price_max` |
| R3 | Khoảng cách đến BK | Geocode + haversine + MapPanel + `max_distance_to_bk_m` |
| R4 | Lọc quận (HBT, Đống Đa, Hoàng Mai…) | FilterPanel + ward→district map |
| R5 | Tiện nghi (điều hòa bắt buộc…) | extractor/parser normalize + filter |
| R6 | SDT chủ trọ trực tiếp | `tel:` link card + modal |
| R7 | Lưu phòng yêu thích (không auth) | localStorage `bkroomfinder_favorites` |
| R8 | Báo cáo tin sai/cũ | localStorage `bkroomfinder_reports` |
| R9 | Crawl nhiều nguồn về 1 chỗ | crawler (Phongtro123 + FB; Meeyland chặn) |
| R10 | Map hiển thị vị trí | Mapbox + BlueprintMap |
| F1 | Room offer trong comment wanted post | `facebook.py`, `main.py` ✅ |
| F2 | Mở rộng wanted ("kiếm phòng" == "cần tìm phòng") | `facebook.py` 39 keyword ✅ |
| F3 | Fix AI parser crash khi LLM trả array | `parser.py` ✅ |
| F4 | Ảnh default listing thiếu ảnh | `public/`, `constants.ts`, `ListingCard`, `DetailModal` ✅ |
| F5 | Ảnh FB hết 403 (giữ signature) + ảnh comment | `facebook.py`, `ListingCard`, `DetailModal` ✅ |

---

## 10. Key Decisions Log

| Date | Decision | Rationale | Rev. |
|------|----------|-----------|------|
| 2025-07-31 | Aggregator only (no marketplace) | Focus search quality | Yes |
| 2025-07-31 | Hybrid parse: extractor + LLM | Cost-effective, handles FB | Yes |
| 2025-07-31 | PWA only + solo dev 6 tuần ~$25/mo | Speed to market | Yes |
| 2026-08-01 | Nguồn MVP: FB + Phongtro123 + Meeyland | FB nơi sv tìm, web ổn định | Yes |
| 2026-08-01 | Crawler chạy thủ công trên máy cá nhân | Solo dev, không server | Yes |
| 2026-08-01 | Embeddings + AI parse qua OpenRouter (`text-embedding-3-small` + `gemma-4-26b-a4b-it:free`) | Key miễn phí; free gemma bị 429 | Yes |
| 2026-08-01 | Ranking: semantic 65% + distance 35% | "Gần BK" quan trọng | Yes |
| 2026-08-01 | Rank/filter phía JS, bỏ RPC `search_listings` | RPC field cũ; data nhỏ | Yes |
| 2026-08-01 | District: match address + ward→district map | `district` null 85% | Yes |
| **2026-08-10** | **Dedup theo `(phone, fingerprint)`**, không SĐT thuần | Cùng chủ nhiều phòng vẫn khác listing | Yes |
| **2026-08-10** | **AI gate comment: LLM chỉ khi có SĐT thiếu address** | Tiết kiệm token, tránh 429 | Yes |
| **2026-08-10** | **Giữ URL ảnh FB đầy đủ (kèm signature)** — Option B | Cắt query → 403; `oe=` expiry chấp nhận, re-crawl refresh | Yes |
| **2026-08-10** | **Ảnh default frontend-only** | Không đụng DB/schema | Yes |
| **2026-08-10** | **Merge docs → 1 PROJECT_XRAY.md** | Giảm file md rác root | Yes |

---

## 11. Deployment

- **Web**: Vercel (free) — `next build`, env từ dashboard.
- **DB**: Supabase free (chạy migration).
- **Crawler**: thủ công trên máy cá nhân (không server/cron). Mục tiêu ~100 listings trước MVP.
- Chi phí: **$0/tháng** (khi OpenRouter có credit).

---

## 12. Common Tasks

| Task | Làm gì |
|------|--------|
| Thêm nguồn crawl | `config/sites.yaml` + extractor → `--site <key>` |
| Thêm FB group | Thêm URL vào `sites.yaml` → `facebook_groups` |
| Chạy crawl FB nền | `cd apps/crawler && nohup venv/bin/python -u -m crawler.main --site facebook_groups > /tmp/fb_crawl.log 2>&1 &` — **bắt buộc `-u`** |
| Sửa ranking | `api/search/route.ts` → `rankListings()` |
| Fix parse bug | Check `raw_listings` → sửa selector/parser → re-crawl |
| Đổi LLM model | `OPENROUTER_MODEL` (free: `google/gemma-4-26b-a4b-it:free`) |
| Refresh data | Re-crawl → upsert theo `source_url`, `expires_at` gia hạn 36h |
| Kiểm tra ảnh FB | `curl -s -o /dev/null -w "%{http_code}\n" "<URL_kèm_query>"` — 200=OK, 403=hết `oe=`, chờ re-crawl |

---

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân / Fix |
|-------------|-------------------|
| `Missing Supabase environment variables` | Thiếu env web/server |
| Map hiện "bản vẽ kỹ thuật" | Thiếu `NEXT_PUBLIC_MAPBOX_TOKEN` — fallback bình thường |
| Search không có kết quả semantic | Embedding vector 0 (key hết credit/lỗi) |
| Meeyland fail | Cloudflare chặn (08/2026) — bỏ qua |
| FB crawler không có bài | Login/captcha → bỏ qua FB |
| `429` AI parse | parser retry 3 lần backoff 10/20/30s; đổi model |
| Lỗi key crawler | Dùng `SUPABASE_SERVICE_KEY` |
| Log crawl trống khi chạy nền | stdout buffered → thêm `-u` |
| Ảnh FB lỗi trên web | URL cũ thiếu signature/hết `oe=` → re-crawl; UI fallback default |
| `'list' object has no attribute 'get'` | LLM trả JSON array → **đã fix**; tái phát thì check model |
| Embedding 402 | OpenRouter hết credit → nạp credit / đổi key / `sentence-transformers` local |
| `pkill -f "crawler.main"` giết nhầm | Giết **mọi** crawler process — cẩn thận thứ tự lệnh |

---

## 14. Testing Strategy & Status

| Layer | Tool | Status |
|-------|------|--------|
| Unit (crawler) | pytest | ✅ **101/101** (81 gốc + 13 phiên + 5 keyword + 2 ảnh) |
| Unit (web) | Vitest | ✅ **39/39** |
| Build | `next build` | ✅ Compiled, 4/4 static |
| Lint | ESLint | ✅ 0 lỗi (chỉ warning `no-img-element` có sẵn) |
| Integration | Playwright E2E | ❌ chưa viết |
| AI Parse Accuracy | Custom eval set | ❌ chưa có |

### QA session 2026-08-10
| Check | Kết quả |
|-------|---------|
| Crawl thực tế (2 lần) | ✅ Comment harvest 3 offers; hết lỗi AI parser; ảnh có signature |
| Ảnh FB sau fix (curl) | ✅ **HTTP 200** image/jpeg 52KB (trước: 403) |
| Asset `room-placeholder.jpg` | ✅ HTTP 200, 1200x800, 256KB |

---

## 15. Success Metrics (MVP)

| Metric | Target |
|--------|--------|
| Search relevance | >80% click top 3 |
| Time to shortlist | <5 phút → 3-5 phòng xem |
| Crawl success rate | >95% per source |
| Parse accuracy (structured) | >95% |
| Parse accuracy (FB/LLM) | >85% |
| Listings live | ~100 bài |

---

## 16. Risks & Mitigations

| Risk | L | I | Mitigation |
|------|---|---|------------|
| FB chặn scrape | High | Med | Bỏ qua FB, chỉ còn web |
| Ảnh FB hết hạn `oe=` | Med | Low | Re-crawl refresh; UI fallback; Option A (Supabase Storage) |
| Source blocks IP / đổi layout | Med | Med | Rate limit, config-driven selectors |
| Supabase free limit | Low | Med | Monitor, optimize |
| OpenRouter rate limit | Low | Low | Fallback extractor, cache, queue |
| Legal/ToS (FB scrape) | Low | High | Login cá nhân + số lượng nhỏ + nội bộ |

---

## 17. Future Improvements

- 🔴 **Embedding 402** — search vector tắt → local embedding (miễn phí), xem plan chi tiết [`.kilo/plans/TIP-003.md`](.kilo/plans/TIP-003.md).
- Scroll sâu hơn `_extract_group_posts` (10 vòng/3 stale → bắt nhiều wanted).
- Sửa Meeyland (bypass CF / sitemap); thêm batdongsan/chotot config; thêm 3-5 FB groups → 100+ listings.
- Landing page + deploy Vercel (S6 còn lại).
- Cải thiện ward→district map; giảm 85% `district` null phía crawler.
- Re-enable pgvector `search_listings` RPC khi schema sạch; ivfflat index cho scale.
- Eval set AI parse (100 label/source); Playwright E2E.
- Option A: download ảnh → Supabase Storage (hết phụ thuộc signature expiry); xóa 7 URL 403 cũ khi re-crawl.

---

## SECURITY CHECKLIST

- ✅ Không có secret trong code (env trong `.env` gitignored)
- ✅ `.env`, `storage_state.json` không commit
- ⚠️ `storage_state.json` là session FB login — nhạy cảm, không push lên public repo

---

## For Future Agents

1. Đọc file này trước — mọi context nằm ở đây.
2. `git log` xem history; nhớ worktrees cũ trong `.kilo/worktrees/` (branch `destiny-bolt`, `easy-range`) — không đụng.
3. Chạy `pnpm web:dev` + `cd apps/crawler && venv/bin/python -m crawler.main --help` verify.
4. Key files: `apps/crawler/config/sites.yaml` (selectors), `packages/supabase/migrations/`, `apps/web/src/lib/supabase.ts`, `apps/crawler/src/crawler/facebook.py`.
5. Current sprint: Sprint 6 — thêm listings + deploy. Trước khi deploy kiểm tra `git init/remote`, `.gitignore`.

---

*X-Ray handover | Vibecode Kit v6.0 | Generated 2026-08-01 | Cập nhật 2026-08-10*