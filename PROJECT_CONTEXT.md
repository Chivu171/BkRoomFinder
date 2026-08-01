# BkRoomFinder - AI-Powered Room Aggregator for Bách Khoa Students

## 📋 Project Overview

**Pain Point**: Sinh viên Bách Khoa Hà Nội mất 2-3h/ngày lướt FB groups, Phongtro123, Meeyland... để tìm phòng trọ. Thông tin phân mảnh, giá không minh bạch, nhiều tin mập mờ/cũ.

**Solution**: Aggregator **crawl + AI parse** tin đăng từ nhiều nguồn (FB groups + web cho thuê) về 1 chỗ, AI trích xuất dữ liệu chuẩn (giá, diện tích, vị trí, tiện ích, SDT chủ trọ) + **AI semantic search** bằng ngôn ngữ tự nhiên + **map** hiển thị vị trí + khoảng cách đến BK.

**Bản chất**: Crawler + AI parse là cốt lõi. Web app chỉ là lớp hiển thị. **KHÔNG** phải marketplace/giao lưu giữa chủ trọ và người thuê — người dùng liên hệ chủ trọ trực tiếp qua SDT.

**Target**: Sv BK + sv các trường quanh khu (~3000-4000 tân sinh viên BK/năm)

---

## 🎯 Core Value Proposition

> "Tìm phòng gần BK đúng tiêu chí, thấy SDT liên hệ ngay - 5 phút thay vì 2h lướt FB"

### Top Filters (từ RRI)
1. **Giá thuê** (chỉ hiện tiền thuê — không tính tổng chi phí điện/nước)
2. **Khoảng cách đến BK** (map-based)
3. **Có điều hòa** (must-have)
4. **Khu vực**: HBT, Đống Đa, Hoàng Mai (quanh BK)

### Pain Killers (MVP)
- **Crawl nhiều nguồn về 1 chỗ**: FB groups + Phongtro123 + Meeyland → dữ liệu chuẩn hóa
- **AI Semantic Search**: "phòng 2tr gần BK có điều hòa" → parse → filter → rank
- **AI trích địa chỉ + geocode free** → hiện marker chính xác trên map
- **SDT chủ trọ hiện trực tiếp** → user gọi ngay
- **Nút báo cáo** listing sai/cũ (đơn giản, local)
- **Lưu phòng yêu thích** (localStorage, không cần đăng nhập)

### Không làm ở MVP (đã xác nhận RRI)
- ❌ Total cost calculator (điện/nước/phí) — chỉ hiện tiền thuê
- ❌ Dedup theo SDT — chấp nhận trùng
- ❌ Verified/scam score
- ❌ Thông báo phòng mới
- ❌ Auth/đăng nhập (users table không cần)

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        MONOREPO (Turborepo)                      │
├─────────────────┬─────────────────┬─────────────────────────────┤
│   apps/web      │  apps/crawler   │    packages/shared-types    │
│   (Next.js 14)  │  (Python       │    (TypeScript interfaces)  │
│   + Supabase    │   Playwright)   │                             │
│   + Mapbox      │                 │                             │
├─────────────────┴─────────────────┴─────────────────────────────┤
│                    packages/supabase                             │
│         (client, migrations, types)                             │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                        SUPABASE (Free Tier)                      │
│  PostgreSQL + pgvector (embedding search)                       │
│  Tables: listings, raw_listings, crawl_logs                     │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🤖 Nguồn dữ liệu & AI Parse Strategy

| Ưu tiên | Nguồn | Phương pháp | Trạng thái |
|---------|-------|-------------|------------|
| **1. Web** (build trước) | Phongtro123 | Custom extractor (CSS + regex) | ✅ Crawl được (URL mới `/tinh-thanh/ha-noi`) |
| **2. Web** | Meeyland | Custom extractor + sitemap-first | ⚠️ Cloudflare chặn cả sitemap + detail (08/2026) |
| **3. FB** | FB groups (công khai) | Playwright headless, KHÔNG cần login | ✅ Crawl được (bài + comment cho thuê) |

**Flow**: Crawler → Custom Extractor (confidence cao → DB) → Low confidence → **OpenRouter free LLM** → Geocode (Nominatim) → Embed (optional) → Supabase

**FB strategy**:
- Crawl bằng **Playwright headless** — hiện KHÔNG cần login (group công khai)
- User cung cấp danh sách URL group (hiện: 2 groups)
- Chỉ giữ bài/comment có dấu hiệu cho thuê (giá/diện tích/cho thuê/pass), bỏ bài tìm ở ghép
- Mỗi comment quảng cáo phòng → 1 listing riêng (permalink làm source_url)
- **Nếu FB chặn** (captcha/khóa login) → **bỏ qua FB, tiếp tục web** (không chống chịu bằng proxy)
- Chấp nhận rủi ro TOS (crawl nội bộ, số lượng nhỏ)

**LLM**: OpenRouter free tier (`google/gemma-4-26b-a4b-it:free` cho chat/parse, `openai/text-embedding-3-small` cho embeddings), abstraction qua `LLM_PROVIDER=openrouter` (fallback OpenAI). AI parse phải **optional** — không có API key vẫn chạy (custom extractor thuần).

---

## ⏰ Crawl & Vận hành

| Config | Value |
|--------|-------|
| **Frequency** | Thủ công trên máy cá nhân (`npm run crawl` / `python -m crawler.main`) — không cron/server |
| **TTL** | 36h (listing quá hạn → ẩn) |
| **Deploy web** | Vercel (free tier, CI từ git) |
| **Mapbox** | Free tier (50k loads) |
| **Mục tiêu data** | ~100 bài khi ra MVP |

---

## 📊 Database Schema (Core)

```sql
-- Raw crawled data (immutable)
raw_listings: id, source_url, source_name, raw_html, raw_json, crawled_at, crawl_log_id

-- Cleaned, enriched listings
listings: id, source_url, source_name, title, price_vnd, area_m2, address,
          lat, lng, district, ward, distance_to_bk_m, walk_time_min,
          amenities[], images[], phones[], description,
          embedding(vector(1536)), crawled_at, expires_at

-- Crawl monitoring
crawl_logs: id, source_name, status, items_found, items_new, items_updated, error_msg, started_at, completed_at
```

*Lưu ý: đã bỏ cost_rules, users (auth), total_monthly_cost_vnd, verified_score, scam_flags khỏi MVP.*

---

## 🗺️ Map Layers (BK Specific)

- **Campus**: Cổng chính + các tòa nhà chính (A, B, C, D...)
- **KTX**: KTX BK (1000 chỗ)
- **Bán kính**: hiển thị khoảng cách đi bộ/đi xe từ listing đến BK

---

## 🚀 MVP Scope (6 Tuần - Solo)

| Sprint | Focus | Deliverable |
|--------|-------|-------------|
| **S2** | Extractor Phongtro123 (sửa URL) + Meeyland (sitemap-first) + AI parse fallback | ✅ Phongtro123 crawl OK (20 listings); Meeyland bị CF chặn |
| **S3** | Embeddings + Semantic search API + Ranking | ✅ OpenRouter embeddings + search API hoạt động (semantic 65% + distance 35%) |
| **S4** | Map UI + distance calc + listing detail + SDT hiển thị | ✅ Done: card có SDT `tel:` trực tiếp, detail modal, report modal, map fallback (chưa cấu hình MAPBOX_TOKEN) |
| **S5** | Search UI (NL input + filters) + Lưu phòng local + Nút báo cáo | ✅ Done: quick suggestions, filter panel (giá/khoảng cách/quận/amenities), sort, favorites localStorage `bkroomfinder_favorites`, report localStorage `bkroomfinder_reports` |
| **S6** | FB group crawler + 100 listings + Landing + Deploy Vercel | ✅ FB crawler OK (headless, 2 groups, bài+comment); cần thêm listings |

---

## 💰 Cost Estimate (Monthly)

| Item | Cost |
|------|------|
| Supabase (Free tier) | $0 |
| Vercel (Free tier) | $0 |
| Mapbox (Free tier: 50k loads) | $0 |
| OpenRouter free LLM | $0 |
| **Total** | **$0/tháng** |

---

## 🔑 Key Decisions Log

| Date | Decision | Rationale | Reversible |
|------|----------|-----------|------------|
| 2025-07-31 | Aggregator only (no marketplace) | Focus search quality, no host onboarding | Yes |
| 2025-07-31 | Hybrid parse: custom extractor + LLM | Cost-effective, handles FB groups | Yes |
| 2025-07-31 | PWA only (no native app) | Speed to market, cross-platform | Yes |
| 2025-07-31 | Monetization defer | Build user love first | Yes |
| 2025-07-31 | Solo dev, 6 weeks, ~$25/mo | Constraint-driven focus | N/A |
| **2026-08-01** | **Người dùng: sv BK + trường quanh khu** | RRI — cùng khu vực, cùng nhu cầu | Yes |
| **2026-08-01** | **Chỉ hiện tiền thuê, KHÔNG tính tổng chi phí** | RRI — user chọn đơn giản | Yes |
| **2026-08-01** | **KHÔNG dedup** | RRI — chấp nhận trùng lặp | Yes |
| **2026-08-01** | **KHÔNG verified score ở MVP** | RRI — ưu tiên data đúng | Yes |
| **2026-08-01** | **Nguồn MVP: FB groups + Phongtro123 + Meeyland** | RRI — FB là nơi sv tìm, web là nguồn crawl ổn | Yes |
| **2026-08-01** | **FB crawl: login cá nhân + scrape; chặn thì bỏ qua** | RRI — không proxy, không bot tài khoản | Yes |
| **2026-08-01** | **Crawler chạy thủ công trên máy cá nhân** | RRI — solo dev đơn giản, không server | Yes |
| **2026-08-01** | **Lưu phòng yêu thích = localStorage, không auth** | RRI — không cần users table | Yes |
| **2026-08-01** | **Web build trước, FB thêm sau** | RRI — web khả thi hơn, FB là bonus | Yes |
| **2026-08-01** | **Embeddings + AI parse qua OpenRouter** (model `openai/text-embedding-3-small` + `google/gemma-4-26b-a4b-it:free`) | Key miễn phí, dùng được embeddings; free gemma bị 429 rate-limit khi gọi nhiều | Yes |
| **2026-08-01** | **FB crawl headless không cần login** | Thử nghiệm thực tế: group công khai hiện không yêu cầu login | Yes |
| **2026-08-01** | **Ranking search: semantic 65% + distance 35%** | "Gần BK" là filter quan trọng, cosine-only đưa listing 9km lên đầu | Yes |
| **2026-08-01** | **Search tính ranking + filter phía JS, bỏ RPC `search_listings`** | RPC trong DB còn field cũ (total_monthly_cost_vnd), không sửa được DB; data <100 listings nên JS đủ nhanh | Yes |
| **2026-08-01** | **District filter: match trong address + ward→district map** | Data crawl lưu `district` null 85% (chỉ có address + ward); map 40+ phường HBT/Đống Đa/Hoàng Mai/Cầu Giấy/... | Yes |
| **2026-08-01** | **Web UI theo RRI hoàn thiện** | Favorites/Report localStorage, SDT `tel:` trực tiếp, filter panel hoạt động, sort client-side, map fallback khi thiếu token | Yes |

---

## 📁 File Structure (Target)

```
BkRoomFinder/
├── PROJECT_CONTEXT.md          # This file
├── turbo.json                  # Turborepo config
├── package.json                # Root package.json (pnpm workspace)
├── pnpm-workspace.yaml
├── .env.example                # Env template
├── apps/
│   ├── web/                    # Next.js 14 App Router
│   │   ├── src/
│   │   │   ├── app/            # Pages (/, /search, /listing/[id], /map)
│   │   │   ├── components/     # UI components
│   │   │   ├── lib/            # Supabase client, utils
│   │   │   ├── hooks/          # React hooks
│   │   │   └── types/          # Local types
│   │   ├── package.json
│   │   ├── tsconfig.json
│   │   ├── next.config.js
│   │   ├── tailwind.config.ts
│   │   └── .env.local
│   └── crawler/                # Python Playwright crawler
│       ├── src/
│       │   ├── crawler/        # Core crawler
│       │   ├── extractors/     # Per-site extractors
│       │   ├── parsers/        # AI parse (LLM fallback)
│       │   └── supabase/       # Supabase client
│       ├── config/             # Site configs (selectors, URLs, FB groups)
│       ├── requirements.txt
│       ├── pyproject.toml
│       └── .env
├── packages/
│   ├── shared-types/           # TypeScript interfaces
│   │   ├── src/
│   │   │   ├── listing.ts
│   │   │   ├── search.ts
│   │   │   └── index.ts
│   │   ├── package.json
│   │   └── tsconfig.json
│   └── supabase/               # Supabase utilities
│       ├── src/
│       │   ├── client.ts
│       │   ├── migrations/
│       │   └── types.ts
│       ├── package.json
│       └── tsconfig.json
└── README.md
```

---

## 🛠️ Tech Stack Versions

| Tool | Version |
|------|---------|
| Node.js | 20.x LTS |
| pnpm | 9.x |
| Next.js | 14.2.x (App Router) |
| React | 18.3.x |
| TypeScript | 5.5.x |
| Tailwind CSS | 3.4.x |
| Supabase JS | 2.45.x |
| Mapbox GL JS | 3.6.x |
| Python | 3.11+ |
| Playwright | 1.46.x |
| OpenAI Python | 1.35.x |
| pgvector | 0.7.x (via Supabase) |

---

## 🧪 Testing Strategy

| Layer | Tool | Target |
|-------|------|--------|
| Unit (crawler) | pytest | Extractors, parsers |
| Unit (web) | Vitest + React Testing Library | Hooks, utils, components |
| Integration | Playwright E2E | Search flow, map, listing detail |
| AI Parse Accuracy | Custom eval set | 100 labeled samples per source |

---

## 📈 Success Metrics (MVP)

| Metric | Target |
|--------|--------|
| **Search relevance** | >80% users click top 3 results |
| **Time to shortlist** | <5 phút từ mở app đến có 3-5 phòng xem |
| **Crawl success rate** | >95% per source per run |
| **Parse accuracy (structured)** | >95% fields correct |
| **Parse accuracy (FB/LLM)** | >85% fields correct |
| **Listings live** | ~100 bài khi ra MVP |

---

## 🚨 Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| FB chặn scrape (captcha/khóa login) | High | Medium | Bỏ qua FB, chỉ còn web sources |
| Source blocks crawler IP | Medium | Medium | Rate limit, respect robots.txt, nhiều nguồn |
| Source changes layout | Medium | Medium | Config-driven selectors, alert on parse confidence drop |
| Supabase free tier limits | Low | Medium | Monitor usage, optimize queries |
| OpenRouter free rate limits | Low | Low | Fallback custom extractor, cache, queue |
| Legal/ToS (FB scrape) | Low | High | Login cá nhân + số lượng nhỏ + nội bộ; user chấp nhận |

---

## 📝 For Future Agents

**If you're picking up this project:**

1. **Read this file first** - it has all context
2. **Check git log** - see what's been built
3. **Run `pnpm install && pnpm dev`** - verify web app runs
4. **Run `cd apps/crawler && python -m crawler.main --help`** - verify crawler works
5. **Check Supabase dashboard** - verify tables, data
6. **Current sprint**: Check `TODO.md` or git branches for in-progress work

**Key files to understand:**
- `apps/crawler/config/sites.yaml` - site selectors (update when layout changes)
- `packages/supabase/migrations/` - DB schema evolution
- `apps/web/src/lib/supabase.ts` - client config
- `apps/crawler/src/extractors/` - per-site parsing logic

**Common tasks:**
- Add new source: Add config in `sites.yaml` → write extractor in `extractors/` → test → add to crawl
- Add FB group: Thêm URL group vào config FB → crawler login + scrape bài đăng
- Improve search: Modify ranking in `apps/web/src/app/api/search/route.ts`
- Fix parse bug: Check `raw_listings` → debug extractor/parser → re-parse affected listings

---

*Generated: 2025-07-31 | Refined after RRI: 2026-08-01 | Vibecode Kit v6.0 | SCAN → RRI → VISION → BLUEPRINT → TASK GRAPH → BUILD*
