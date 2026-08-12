# TODO — Next Feature

## 🔴 P1: Local Embedding Migration (fix OpenRouter 402)

OpenRouter hết credit → mọi embedding call (crawler ghi vector listing + web sinh vector câu
query) đều fail 402 → semantic search đang fallback 100% distance-only ranking.

Plan chi tiết đã viết ở [`.kilo/plans/TIP-003.md`](.kilo/plans/TIP-003.md) — tóm tắt:

- Đổi sang model local free `multilingual-e5-small` (384 dim), chạy **cả 2 phía**:
  crawler (Python, `sentence-transformers`) và web (Node/Next.js, `@xenova/transformers`) —
  bắt buộc cả 2 dùng chung 1 "không gian vector" thì cosine similarity mới có nghĩa.
- Migrate DB: `listings.embedding` từ `vector(1536)` → `vector(384)`.
- Backfill lại embedding cho ~35 listing hiện có (đang `NULL`).
- ⚠️ Rủi ro cần spike trước khi làm: model ONNX ~470MB có thể **không fit** giới hạn size
  function free-tier của Vercel — nếu vậy phải đổi kiến trúc phía web trước khi động vào
  DB migration (xem mục "Fallback option B" trong TIP-003.md).

**Việc đầu tiên khi bắt tay vào**: spike thử `@xenova/transformers` trên 1 API route Vercel
xem có deploy được không, trước khi viết migration.
