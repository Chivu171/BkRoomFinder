# BkRoomFinder

> AI-Powered Room Aggregator cho sinh viên Bách Khoa Hà Nội — "5 phút thay vì 2h lướt FB"

BkRoomFinder gom tin đăng phòng trọ từ nhiều nguồn (Facebook groups + web cho thuê) về một nơi, dùng **AI parse** để trích xuất dữ liệu chuẩn (giá, diện tích, địa chỉ, tiện nghi, SDT) và cho phép **tìm kiếm bằng ngôn ngữ tự nhiên** + **bản đồ** hiển thị vị trí & khoảng cách đến BK.

**Bản chất**: Crawler + AI parse là cốt lõi. Web app chỉ là lớp hiển thị. **Không phải** marketplace — người dùng liên hệ chủ trọ trực tiếp qua SDT.

---

## ✨ Tính năng

- 🔍 **AI Semantic Search**: nhập "phòng 2tr gần BK có điều hòa" → tự động trích xuất filter → search + rank
- 🗺️ **Bản đồ vị trí**: Mapbox marker + vòng tròn bán kính quanh BK; fallback bản đồ blueprint (không cần token)
- 💰 **Bộ lọc top**: giá tối đa/tháng, khoảng cách đến BK (≤1/3/5km), quận, tiện nghi
- 📞 **SDT chủ trọ trực tiếp**: nút gọi `tel:` ngay trên card & modal chi tiết
- ❤️ **Lưu phòng yêu thích**: localStorage, không cần đăng nhập
- 🚩 **Nút báo cáo** tin sai/cũ: localStorage
- 🤖 **Crawler** headless (Playwright) cho FB groups + web; AI parse fallback khi confidence thấp

## 🏗️ Kiến trúc

```
┌──────────────────────────────────────────────────────────────┐
│                      MONOREPO (Turborepo)                     │
├────────────────┬────────────────┬────────────────────────────┤
│  apps/web      │  apps/crawler  │  packages/shared-types     │
│  (Next.js 14)  │  (Python +     │  (TS interfaces)           │
│  + Mapbox      │   Playwright)  │                            │
├────────────────┴────────────────┴────────────────────────────┤
│              packages/supabase (client, migrations)          │
└──────────────────────────┬───────────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────────┐
│                SUPABASE (Free tier)                           │
│  PostgreSQL + pgvector | tables: listings, raw_listings,     │
│  crawl_logs                                                  │
└──────────────────────────────────────────────────────────────┘
```

## 🧰 Tech Stack

| Layer | Tech |
|-------|------|
| Monorepo | Turborepo 2.x + pnpm 9 + Node 20+ |
| Web | Next.js 14 (App Router), React 18, TypeScript 5.5, Tailwind 3.4, Mapbox GL JS 3.6 |
| Crawler | Python 3.11+, Playwright, BeautifulSoup, httpx, pydantic |
| LLM/Embeddings | OpenRouter free tier (`openai/text-embedding-3-small`, `google/gemma-4-26b-a4b-it:free`) hoặc OpenAI |
| DB | Supabase (PostgreSQL + pgvector) |

## 🚀 Bắt đầu nhanh

### Yêu cầu
- Node.js ≥ 20, pnpm ≥ 9
- Python ≥ 3.11 (cho crawler)
- Tài khoản Supabase (free) + Mapbox token (optional) + OpenRouter key (optional)

### 1. Cài đặt & chạy web

```bash
pnpm install
cp .env.example .env.local           # thêm giá trị thật
pnpm web:dev                         # http://localhost:3000
```

Web chạy được với dữ liệu có sẵn trong Supabase. Nếu chưa cấu hình `MAPBOX_TOKEN`, bản đồ tự fallback sang kiểu "bản vẽ kỹ thuật".

### 2. Chạy crawler

```bash
cd apps/crawler
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example ../../apps/crawler/.env   # (hoặc tự tạo, xem mục Env)
python -m crawler.main --help

# Crawl 1 site / nhiều site / tất cả
python -m crawler.main --site phongtro123
python -m crawler.main --sites phongtro123,facebook_groups
python -m crawler.main --all --max-pages 3
```

> ⚠️ Crawler chạy **thủ công trên máy cá nhân** — không có cron/server. Listing hết hạn sau **36h** (ẩn tự động qua `expires_at`).

**Crawl Facebook (khuyến nghị đăng nhập):**

FB giới hạn bài hiển thị khi chưa đăng nhập (~3-4 bài/group). Để lấy đầy đủ, export session đã đăng nhập trước khi crawl:

```bash
cd apps/crawler
python scripts/export_fb_cookies.py   # mở browser, đăng nhập FB, nhấn Enter → lưu storage_state.json
python -m crawler.main --site facebook_groups   # tự dùng session
```

Detection bài cho thuê dùng **scoring** (giá/diện tích/verb "cho thuê"/SDT… ≥ ngưỡng) và loại bài "đi tìm phòng/ở ghép" qua negative signals. Nếu không có session, crawler vẫn chạy nhưng ít bài hơn.

**Thu hoạch comment dưới bài "cần tìm phòng":** chủ trọ thường trả lời bài hỏi bằng quảng cáo phòng của họ. Crawler mở từng wanted post, moi offer từ comment (chỉ cần có giá/địa chỉ/SĐT), và dedup xuyên bài: cùng SĐT + cùng nội dung (fingerprint đã bỏ SĐT) → 1 listing; cùng SĐT nhưng khác phòng (giá/địa chỉ khác) → giữ riêng. Config qua `.env` (`FB_MAX_WANTED_POSTS`, `FB_MAX_OFFERS_PER_POST`, `FB_HARVEST_PARALLEL`, `FB_HARVEST_BUDGET_SEC`, `FB_USE_AI_FOR_COMMENTS`).

## 🔧 Env Variables

Xem [`.env.example`](.env.example) đầy đủ. Khác biệt giữa 2 app:

**`apps/web/.env.local`**
- `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` (server-side)
- `NEXT_PUBLIC_MAPBOX_TOKEN`, `NEXT_PUBLIC_APP_URL`
- `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OPENROUTER_MODEL`

**`apps/crawler/.env`**
- `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`
- `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OPENROUTER_MODEL`
- `LLM_PROVIDER`, `CRAWLER_PROXY_URL` (optional), `CRAWLER_USER_AGENTS`

## 🗄️ Database

Migration: `packages/supabase/supabase/migrations/001_initial_schema.sql`

| Table | Vai trò |
|-------|---------|
| `raw_listings` | Dữ liệu thô (HTML/text) — immutable |
| `listings` | Tin đã làm sạch + enrichment (lat/lng, distance_to_bk_m, embedding vector(1536), expires_at) |
| `crawl_logs` | Theo dõi mỗi lần crawl (items_found/new/updated, error) |

> TTL 36h: `expires_at = crawled_at + 36h`; web chỉ query listing còn hạn.

## 📁 Cấu trúc chính

```
apps/web/src/
  app/             # Trang (/, layout, api/search)
  components/      # TopBar, SearchStage, FilterPanel, ListingCard,
                   # MapPanel, BlueprintMap, DetailModal, ReportModal
  lib/             # constants (quận/tiện nghi/options), utils, amenities
apps/crawler/src/crawler/
  main.py          # CLI + pipeline: crawl → extract → (AI parse) → geocode → embed → upsert
  extractor.py     # Extract theo CSS selector/regex (per-site)
  parser.py        # AI parse (OpenRouter) cho HTML + FB text
  facebook.py      # Crawler FB groups headless (lọc bài cho thuê)
  geocoder.py      # Nominatim → lat/lng + haversine distance
  embedder.py      # text-embedding-3-small (optional)
  supabase_client.py  # Upsert listings/raw/crawl_logs
apps/crawler/config/sites.yaml   # Selector cho từng nguồn
packages/supabase/migrations/    # Schema
packages/shared-types/src/       # TS interfaces dùng chung
```

## 🔍 Nguồn dữ liệu & trạng thái

| Nguồn | Phương pháp | Trạng thái |
|-------|-------------|------------|
| Phongtro123 | Custom extractor (CSS + regex) | ✅ Crawl OK |
| FB groups (2 groups) | Playwright headless, không cần login | ✅ Crawl OK (bài + comment) |
| Meeyland | Custom extractor + sitemap | ⚠️ Bị Cloudflare chặn (08/2026) |

## 🛠️ Scripts

| Lệnh (root) | Mô tả |
|-------------|-------|
| `pnpm dev` | Chạy toàn bộ workspace (dev) |
| `pnpm web:dev` | Chỉ web (Next.js :3000) |
| `pnpm build` / `pnpm lint` / `pnpm typecheck` | Build / lint / typecheck tất cả |
| `pnpm db:migrate` | Chạy migration Supabase |

## 📄 Tài liệu khác

- [PROJECT_XRAY.md](PROJECT_XRAY.md) — X-Ray handover: kiến trúc chi tiết, data flow, API, tra cứu nhanh
- [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) — bối cảnh sản phẩm, quyết định RRI, scope MVP

## 📈 Roadmap MVP (6 tuần)

| Sprint | Trạng thái |
|--------|-----------|
| S2: Extractor Phongtro123 + AI parse | ✅ |
| S3: Embeddings + Semantic search API | ✅ |
| S4: Map UI + distance + detail + SDT | ✅ |
| S5: Search UI + lọc + lưu phòng + báo cáo | ✅ |
| S6: FB crawler + 100 listings + Landing + Deploy | 🚧 |

## 💰 Chi phí

$0/tháng (Supabase/Vercel/Mapbox/OpenRouter free tier).

---

*Generated: 2026-08-01 | Vibecode Kit v6.0*
