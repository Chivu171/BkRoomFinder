# RRI REPORT — BkRoomFinder

> Vibecode Kit v6.0 — Reverse Requirements Interview
> Generated: 2026-08-07
> Based on: PROJECT_CONTEXT.md RRI section + code analysis

---

## Personas Interviewed

| # | Persona | Source |
|---|---------|--------|
| 1 | **End User** (sinh viên BK) | RRI 2026-08-01 in PROJECT_CONTEXT.md |
| 2 | **Business Analyst** | Project owner decisions log |
| 3 | **QA / Tester** | VERIFY-report.md, existing test coverage |
| 4 | **Developer** (solo dev / future agent) | PROJECT_CONTEXT.md "For Future Agents" section |
| 5 | **Operator / DevOps** | CI/CD workflows, Vercel deploy config |

---

## 1. End User — Sinh viên Bách Khoa Hà Nội

### Pain Points
- Mất 2-3h/ngày lướt FB groups, Phongtro123, Meeyland để tìm phòng trọ
- Thông tin phân mảnh, giá không minh bạch, nhiều tin mập mờ/cũ
- Khó tìm phòng **gần BK** với đủ tiện nghi (điều hòa bắt buộc)

### Goals
| Goal | Priority | How System Addresses |
|------|----------|---------------------|
| Tìm phòng ≤ 5 triệu gần BK | High | Semantic search + distance ranking (65% semantic + 35% distance) |
| Có điều hòa | High | Amenities filter, "điều hòa" keyword in search |
| Thấy SDT ngay | High | `tel:` link trực tiếp trên card & modal |
| Không cần đăng nhập | High | localStorage favorites, không auth |
| Báo cáo tin sai/cũ | Medium | ReportModal → localStorage `bkroomfinder_reports` |

### Must-Have Features (MVP Priority)
1. AI Semantic Search — "phòng 2tr gần BK có điều hòa"
2. Bộ lọc: giá tối đa, khoảng cách ≤1/3/5km, quận, tiện nghi
3. Bản đồ vị trí + vòng tròn bán kính quanh BK
4. SDT chủ trọ trực tiếp (nút gọi)
5. Lưu phòng yêu thích (localStorage)
6. Nút báo cáo

### Explicitly Out of Scope (Do NOT Build)
- ❌ Total cost calculator (điện/nước/phí) — chỉ hiện tiền thuê
- ❌ Verified/scam score
- ❌ Thông báo phòng mới
- ❌ Auth/đăng nhập
- ❌ Dedup theo SDT
- ❌ Marketplace (không phải nền tảng giao dịch)

### Success Metrics (from End User perspective)
| Metric | Target |
|--------|--------|
| Search relevance | >80% users click top 3 results |
| Time to shortlist | <5 phút từ mở app đến có 3-5 phòng xem |
| Listings live | ~100 bài khi ra MVP |

---

## 2. Business Analyst

### Business Model
- **One-liner**: Crawler (data ingestion) + AI parse (data extraction) + Web UI (display)
- **Not a marketplace** — users contact landlords directly via phone
- **Cost target**: $0/tháng (Supabase free, Vercel free, Mapbox free, OpenRouter free)
- **Solo dev, 6 weeks** constraint

### Data Sources Strategy
| Priority | Source | Method | Status |
|----------|--------|--------|--------|
| 1 | Phongtro123 | Custom extractor (CSS + regex) | ✅ Crawl OK |
| 2 | Meeyland | sitemap-first + custom extractor | ❌ Cloudflare chặn |
| 3 | Facebook Groups | Playwright headless, scoring-based filtering | ✅ Crawl OK |

### Key Business Decisions
| Date | Decision | Rationale | Reversible |
|------|----------|-----------|------------|
| 2026-08-01 | Aggregator only (no marketplace) | Focus search quality | Yes |
| 2026-08-01 | Hybrid parse: custom + LLM | Cost-effective, handles FB | Yes |
| 2026-08-01 | PWA only (no native app) | Speed to market | Yes |
| 2026-08-01 | Monetization defer | Build user love first | Yes |
| 2026-08-01 | OpenRouter free tier | $0 cost, embeddings work | Yes |
| 2026-08-01 | Ranking: semantic 65% + distance 35% | "Gần BK" is critical | Yes |
| 2026-08-01 | Search in JS, not DB RPC | RPC uses stale columns | Yes |
| 2026-08-01 | No auth, localStorage favorites | No users table needed | Yes |
| 2026-08-01 | FB crawl: login cá nhân, bỏ qua nếu chặn | No proxy, no bot accounts | Yes |
| 2026-08-01 | Crawler thủ công trên máy cá nhân | Solo dev, không server | N/A |

---

## 3. QA / Tester

### Current Test Coverage
| Area | Tool | Existing Tests | Gap |
|------|------|----------------|-----|
| Extractor regex | pytest | 49 tests (price, area, phone, amenity, district/ward) | — |
| FB crawler | pytest | 25 tests (challenge detection, rental scoring) | — |
| Search utils | Vitest | 39 tests (parseQueryRegex, rankListings, cosineSimilarity) | — |
| **Component tests** | — | ❌ None | Need ListingCard, FilterPanel, MapPanel |
| **E2E tests** | Playwright | ❌ None (mentioned but not built) | Need full search flow |
| **AI parse accuracy** | -- | ❌ None | Need 100 labeled samples per source |
| **Crawler coverage** | -- | -- | Crawler4AI path, geocoder, embedder untested |

### Known Limitations (documented in VERIFY-report.md)
| Issue | Status | Recommendation |
|-------|--------|----------------|
| "3tr5" compact format → 3M not 3.5M | Known gap | Add separate regex |
| "5 trăm" → 5M not 500K | Known gap | Reorder patterns |
| "đỗ xe" not in amenity keywords | Known gap | Add "đỗ xe" |
| "Hoàn Kiếm" not in district list | Known gap | Add to list |
| `debug_*.html` files in production | Known gap | Remove or guard with debug flag |

### Quality Bar
- Parse accuracy (structured): >95%
- Parse accuracy (FB/LLM): >85%
- Crawl success rate: >95% per source per run
- Search relevance: >80% click top 3

---

## 4. Developer (Solo Dev / Future Agent)

### Key Files to Understand
1. `apps/crawler/config/sites.yaml` — site selectors (update when layout changes)
2. `packages/supabase/supabase/migrations/` — DB schema evolution
3. `apps/web/src/lib/utils.ts` — client config (actually in supabase/src/client.ts)
4. `apps/crawler/src/extractor.py` — per-site parsing logic

### Common Tasks
| Task | How |
|------|-----|
| Add new source | Add config in `sites.yaml` → write extractor → test → add to crawl |
| Add FB group | Thêm URL group vào config FB → crawler login + scrape |
| Improve search | Modify ranking in `apps/web/src/lib/search-utils.ts` |
| Fix parse bug | Check `raw_listings` → debug extractor/parser → re-parse |

### Developer Experience
- ✅ pnpm workspace with turbo
- ✅ TypeScript strict typing
- ✅ Python with pydantic models
- ✅ Test scripts: `pnpm web:test`, `cd apps/crawler && pytest tests/ -v`
- ✅ Type checking: `pnpm typecheck`, `python -m py_compile`
- ⚠️ No hot reload for crawler (CLI-based)
- ⚠️ Debug artifacts: `debug_{site_key}.html` written in extractor.py

### Constraints & Limitations
- 6-week solo dev timeline
- $0/month budget (all free tiers)
- No dedicated server (crawler runs manually locally)
- No DB write access for web (RLS: public read only for listings)

---

## 5. Operator / DevOps

### Deployment
| Component | Platform | Status |
|-----------|----------|--------|
| Web app | Vercel (free tier) | ✅ CI/CD configured |
| Database | Supabase (free tier) | ✅ Migrations ready |
| Crawler | Local machine (manual) | ✅ CLI script |
| Map | Mapbox (free: 50k loads) | ✅ Fallback: BlueprintMap SVG |
| Embeddings/Search | OpenRouter free tier | ✅ Fallback: regex-only |

### CI/CD Pipeline (`.github/workflows/ci.yml`)
| Step | Web | Crawler |
|------|-----|---------|
| Type check | `pnpm typecheck` (0 errors) | `py_compile` (0 errors) |
| Lint | `pnpm lint` | `ruff check` |
| Build | `pnpm build` | — |
| Test | `npx vitest run` (39 passed) | `pytest -v` (81 passed) |

### Deploy Pipeline (`.github/workflows/deploy.yml`)
- Trigger: push to main
- Platform: Vercel
- Build: `pnpm build` + `pnpm install --frozen-lockfile`

### Operations Notes
- Listings TTL: 36h (auto-expire via `expires_at`)
- Crawler: manual run, no cron
- FB groups: 2 configured, headless crawl without login (with fallback if blocked)
- Env vars: web reads `NEXT_PUBLIC_*` for browser, `SUPABASE_*` for server; crawler reads from `.env` (not committed)

---

## Requirements Matrix

| ID | Requirement | Source | Priority | Implemented | Tested |
|----|-------------|--------|----------|-------------|--------|
| RQ-01 | AI Semantic Search (NL → filters) | End User | High | ✅ | ✅ (regex path tested; LLM path tested via mock) |
| RQ-02 | Search ranking: 65% semantic + 35% distance | BA/R1 | High | ✅ | ✅ |
| RQ-03 | Price filter (max per month) | End User | High | ✅ | ✅ |
| RQ-04 | Distance filter (≤1/3/5km to BK) | End User | High | ✅ | ✅ |
| RQ-05 | District filter (HBT, Đống Đa, etc.) | End User | High | ✅ | ✅ (with ward fallback) |
| RQ-06 | Amenities filter (điều hòa, wifi, etc.) | End User | High | ✅ | ✅ |
| RQ-07 | Mapbox map + BK marker + radius circle | End User | High | ✅ | ❌ (no E2E) |
| RQ-08 | BlueprintMap fallback (no Mapbox token) | End User | High | ✅ | ❌ |
| RQ-09 | SDT `tel:` link on card | End User | High | ✅ | ❌ |
| RQ-10 | Detail modal with full info | End User | High | ✅ | ❌ |
| RQ-11 | Lưu phòng (localStorage favorites) | End User | High | ✅ | ❌ |
| RQ-12 | Báo cáo tin sai/cũ (localStorage) | End User | Medium | ✅ | ❌ |
| RQ-13 | Quick suggestions chips | End User | Medium | ✅ | ❌ |
| RQ-14 | Sort options (relevance/price/distance) | End User | Medium | ✅ | ❌ |
| RQ-15 | Crawl Phongtro123 | BA/S1 | High | ✅ | ✅ |
| RQ-16 | Crawl Facebook Groups | BA/S3 | High | ✅ | ✅ (25 tests) |
| RQ-17 | Crawl Meeyland | BA/S2 | Medium | ❌ (Cloudflare blocked) | ❌ |
| RQ-18 | AI parse fallback (low confidence) | BA | Medium | ✅ | ❌ |
| RQ-19 | Geocode (Nominatim) | BA | Medium | ✅ | ❌ |
| RQ-20 | Embeddings (text-embedding-3-small) | BA | Medium | ✅ | ❌ |
| RQ-21 | TTL 36h listing expiry | BA | High | ✅ | ❌ |
| RQ-22 | No auth (no login required) | End User | High | ✅ | ❌ |
| RQ-23 | $0/month operational cost | BA | High | ✅ | ❌ |
| RQ-24 | CI/CD pipeline | Operator | High | ✅ | ❌ |
| RQ-06 | PWA (installable web) | BA | Medium | ⚠️ (no manifest/service worker visible) | ❌ |

### Explicitly Excluded (Will NOT Build — RRI Confirmed)
| Feature | Reason |
|---------|--------|
| Auth/đăng nhập | RRI: không cần users table, localStorage đủ |
| Total cost calculator | RRI: chỉ hiện tiền thuê, user chọn đơn giản |
| Verified/scam score | RRI: ưu tiên data đúng, không phức tạp hoá |
| Thông báo phòng mới | RRI: defer monetization |
| Dedup theo SDT | RRI: chấp nhận trùng lặp |
| Marketplace | RRI: không phải nền tảng giao dịch |

---

## Decisions Log (RRI Phase)

| Decision | Rationale | Reversible |
|----------|-----------|------------|
| Search ranking 65% semantic + 35% distance | "Gần BK" critical; cosine-only pushes 9km listings to top | Yes |
| JS ranking, not DB RPC | RPC uses stale `total_monthly_cost_vld` field; <100 listings so JS fast | Yes |
| District filter via ward→district map | 85% listings have null `district`; need fallback to infer from address | Yes |
| No Mapbox → BlueprintMap SVG fallback | $0 budget, free tier may run out; need offline-capable fallback | Yes |
| AI parse optional (no key → regex only) | Free tier rate-limited (429); must work without API key | Yes |
| FB crawl headless no login | Public groups accessible without login (tested in S4) | Yes |
| Skip blocked FB groups, continue web | Don't let FB anti-bot kill entire crawl | Yes |
| Debug HTML save in extractor | Useful during dev; should be behind debug flag in prod | Yes (cleanup needed) |
| Shared types include non-MVP fields | Schema ahead of implementation; types are a superset | Yes (schema drift risk) |

---

## Open Questions (for future resolution)

| # | Question | Persona | Priority |
|---|----------|---------|----------|
| 1 | Should Meeyland be retried with a different anti-bot strategy (Crawler4AI magic mode)? | Dev/BA | Low |
| 2 | Should the `debug_*.html` writes be guarded behind an env flag? | Dev | Medium |
| 3 | Should shared-types be pruned to match MVP scope, or kept as superset? | Dev | Medium |
| 4 | Should district/ward inference move to crawler (at ingest time) or stay in web (at search time)? | Dev | Medium |
| 5 | PWA manifest + service worker — still needed for "installable" experience? | BA/User | Low |

---

*End of RRI Report — Vibecode Kit v6.0*
*