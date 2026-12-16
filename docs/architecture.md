# Kiến trúc kỹ thuật – Digital Business Card

> Đợt 1 – Bộ thiết kế kỹ thuật. Phiên bản 1.0 – 16/12/2026.
> Tài liệu này đã áp dụng các quyết định của chủ dự án ngày 16/12/2026 (xem `README.md`, mục 2), các quyết định đó **ghi đè** tài liệu đặc tả gốc.

## 1. Các module nghiệp vụ

| # | Module | Trách nhiệm chính | Đợt triển khai |
|---|--------|-------------------|----------------|
| M1 | **Auth** | Đăng nhập, refresh/thu hồi phiên, bắt đổi mật khẩu, lịch sử đăng nhập, rate limit | 3 |
| M2 | **Users** | Tài khoản duy nhất toàn hệ thống, khóa/mở, Super Admin đặt lại mật khẩu, Super Admin đổi email | 3 |
| M3 | **Organization** | Công ty, thương hiệu, phòng ban (cây), chức danh | 3 |
| M4 | **Membership** | Quan hệ nhân viên – công ty (phòng ban, chức danh, mã NV, ngày, trạng thái, vai trò) | 3 |
| M5 | **RBAC** | 2 vai trò (Super Admin, Nhân viên), mã quyền, kiểm tra theo công ty và theo bản ghi; bảng vai trò mở rộng được | 3 |
| M6 | **Profile Fields** | Định nghĩa trường động toàn hệ thống + cấu hình riêng mỗi công ty | 4 |
| M7 | **Profiles** | Hồ sơ danh thiếp (1/người/công ty), phiên bản bất biến, khôi phục phiên bản | 4 |
| M8 | **QR** | Token ngẫu nhiên, vòng đời QR độc lập, ảnh QR (PNG/SVG), ghi nhận lượt quét + IP | 5 |
| M9 | **Public Card** | Trang công khai `/card/{token}`, vCard, trang lỗi/khóa/nghỉ việc | 5 |
| M10 | **Templates** | Mẫu chung/mẫu công ty, version mẫu, cấp quyền dùng mẫu, mẫu mặc định | 6 |
| M11 | **Rendering & Export** | Render mặt trước/sau, xuất PDF 90×54 mm, in hàng loạt, lịch sử xuất | 6 |
| M12 | **Offboarding** | Xử lý nghỉ việc theo từng công ty (5 phương án) | 4–5 |
| M13 | **Audit & Reports** | Audit log, nhật ký hồ sơ, báo cáo lượt quét | xuyên suốt |
| M14 | **Storage** | Upload ảnh/logo, giới hạn dung lượng, local → S3-compatible | 3 |
| M15 | **i18n** | Giao diện tiếng Việt (mặc định) / tiếng Anh | 2–3 |

Module **Approvals** của tài liệu gốc **bị loại bỏ** theo quyết định của chủ dự án.

## 2. Sơ đồ kiến trúc tổng thể

```mermaid
flowchart LR
    subgraph Client
        B[Trình duyệt<br/>Desktop / Mobile]
        S[Điện thoại quét QR]
    end

    subgraph Docker["Docker Compose (1 domain chung)"]
        N[Nginx<br/>reverse proxy + TLS]
        F[Frontend<br/>Next.js + TS + Tailwind<br/>next-intl vi/en]
        A[Backend API<br/>FastAPI /api/v1]
        W[Worker<br/>render PDF, job định kỳ]
        P[(PostgreSQL 16)]
        R[(Redis<br/>rate limit, hàng đợi job)]
        ST[(Storage<br/>local volume → S3)]
    end

    B --> N
    S --> N
    N -- "/" --> F
    N -- "/api/*" --> A
    N -- "/media/*" --> ST
    F -- "SSR fetch nội bộ" --> A
    A --> P
    A --> R
    A --> ST
    W --> P
    W --> R
    W --> ST
```

- **Một domain chung**: Nginx định tuyến `/api/*` sang FastAPI, còn lại sang Next.js. Frontend và API cùng origin nên cookie refresh token dùng được `SameSite=Strict`, CORS chỉ cần mở cho môi trường dev.
- **Trang công khai `/card/{token}`** render phía server (Next.js SSR) để tải nhanh trên điện thoại và có thẻ meta chia sẻ.
- **Worker** (cùng code backend, chạy lệnh khác) xử lý xuất PDF hàng loạt và các job định kỳ (đánh dấu QR hết hạn, gỡ IP lượt quét quá hạn lưu). Đợt 2 có thể khởi tạo worker rỗng; dùng **ARQ** hoặc **RQ** trên Redis (nhẹ hơn Celery).

## 3. Lựa chọn công nghệ

| Lớp | Lựa chọn | Lý do |
|-----|----------|-------|
| Frontend | Next.js (App Router) + TypeScript + Tailwind CSS | Theo đặc tả; SSR cho trang công khai |
| UI kit | shadcn/ui (Radix) + lucide-react | Component tái sử dụng, dễ làm giao diện Navy/Gold |
| Form | react-hook-form + zod | Validate theo cấu hình trường động |
| Data fetching | TanStack Query | Cache, phân trang, invalidation |
| i18n | next-intl, locale `vi` mặc định, `en` | Quyết định #11 |
| Backend | FastAPI + Pydantic v2 | Theo đặc tả |
| ORM / migration | SQLAlchemy 2.0 (async) + Alembic | Theo đặc tả |
| Hash mật khẩu | Argon2id (`argon2-cffi`) | Thuật toán an toàn, khuyến nghị OWASP |
| Token | JWT access 15 phút + refresh token xoay vòng (lưu hash trong DB) | Thu hồi phiên được |
| QR | `segno` (PNG/SVG) | Thuần Python, xuất vector cho bản in |
| PDF | Playwright (Chromium headless) render HTML → PDF | Dùng chung template HTML/CSS với bản xem trước, hỗ trợ mm/bleed |
| Rate limit | Redis + middleware (slowapi) | Endpoint đăng nhập, trang công khai |
| Test | pytest + httpx (backend), Vitest + Playwright (frontend) | |
| Log | structlog JSON, request-id | Truy vết lỗi |

## 4. Kiến trúc backend theo lớp

```text
Router (api/v1/*)  →  Dependencies (auth, company context, permission)
        ↓
Service (nghiệp vụ, transaction, audit)
        ↓
Repository (truy vấn SQLAlchemy, luôn lọc company_id)
        ↓
Models (SQLAlchemy)  ←→  PostgreSQL
```

Nguyên tắc:

1. **Company context**: mọi request mang header `X-Company-Id` (công ty đang làm việc, chọn ở ô chuyển công ty). Dependency `get_company_context` kiểm tra người dùng có membership còn hiệu lực ở công ty đó (hoặc là Super Admin) rồi mới cho đi tiếp. Repository nhận `company_id` bắt buộc, không có hàm "lấy theo id" không kèm phạm vi công ty.
2. **Kiểm tra quyền 2 lớp**: (a) quyền theo hành động `require_permission("profile.update_any")`; (b) quyền theo bản ghi (`profile.user_id == current_user.id` hoặc là Super Admin). Truy cập bản ghi khác công ty trả **404** (không lộ sự tồn tại), thiếu quyền trên bản ghi cùng công ty trả **403**.
3. **Audit** ghi trong cùng transaction với thao tác nghiệp vụ.
4. **Không lộ ID nội bộ ra trang công khai**: API công khai chỉ nhận token QR, trả DTO riêng không có UUID nội bộ.
5. **Lỗi thống nhất**: `{ "error": { "code": "PROFILE_NOT_FOUND", "message": "...", "details": {...}, "request_id": "..." } }`; mã `code` dùng làm khóa i18n ở frontend.
6. **Phân trang chuẩn**: `?page=1&page_size=20&sort=-created_at&q=...`, trả `{ items, page, page_size, total }`.

## 5. Bảo mật (ánh xạ Phần IX đặc tả)

| Yêu cầu | Cách đáp ứng |
|---------|--------------|
| Hash mật khẩu | Argon2id |
| Không lộ secret | `.env` + `.env.example`, không commit secret, seed đọc mật khẩu demo từ biến môi trường |
| Phiên đăng nhập | Access JWT 15' (memory), refresh 14 ngày (cookie httpOnly, Secure, SameSite=Strict), xoay vòng, phát hiện dùng lại |
| Thu hồi phiên | Bảng `user_sessions`; khóa tài khoản / reset mật khẩu / đổi email ⇒ thu hồi toàn bộ phiên; `users.token_version` để vô hiệu access token ngay |
| Chống truy cập chéo | Company context + repository bắt buộc company_id + test tự động cho 5 tình huống Phần IX |
| Token QR | 128 bit ngẫu nhiên (`secrets.token_urlsafe(16)` → 22 ký tự), unique |
| Upload | Chỉ JPEG/PNG/WebP (kiểm magic bytes), ≤ 5 MB, resize/strip EXIF bằng Pillow, tên file ngẫu nhiên |
| Rate limit | Login: 5 lần/phút/IP + khóa tạm sau 10 lần sai; trang công khai: 60 req/phút/IP |
| Backup | Service `pg-backup` (pg_dump hằng ngày, giữ 14 bản) trong compose production |
| CORS | Cùng origin; dev mở `http://localhost:3000` |

## 6. Môi trường và Docker Compose (thiết kế cho Đợt 2)

| Service | Image | Ghi chú |
|---------|-------|---------|
| `nginx` | nginx:alpine | Chỉ có ở profile production; dev truy cập thẳng |
| `frontend` | node:22-alpine | Dev: `next dev` hot reload; prod: `next build` standalone |
| `backend` | python:3.12-slim | Dev: `uvicorn --reload`; prod: gunicorn + uvicorn workers. Entrypoint chạy `alembic upgrade head` |
| `worker` | cùng image backend | `arq app.worker.WorkerSettings` |
| `db` | postgres:16-alpine | Volume `pgdata`, healthcheck |
| `redis` | redis:7-alpine | |

File: `docker-compose.yml` (chung) + `docker-compose.override.yml` (dev) + `docker-compose.prod.yml`.

## 7. Cấu trúc thư mục đề xuất

Giữ khung của đặc tả, điều chỉnh: bỏ `approvals`, thêm `i18n`, `worker`, `rendering`, tách backend theo **module dọc** (mỗi module có router/schemas/service/repository) để mỗi đợt làm việc trên thư mục riêng, tránh file lớn.

```text
digital-business-card/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── [locale]/
│   │   │   │   ├── (auth)/
│   │   │   │   │   ├── login/
│   │   │   │   │   ├── change-password/        # bắt buộc đổi MK sau khi Super Admin reset
│   │   │   │   │   └── forgot-password/        # trang hướng dẫn liên hệ Super Admin
│   │   │   │   ├── (dashboard)/
│   │   │   │   │   ├── dashboard/
│   │   │   │   │   ├── my-cards/               # hồ sơ của tôi (nhân viên)
│   │   │   │   │   ├── profiles/               # hồ sơ toàn công ty (Super Admin)
│   │   │   │   │   ├── employees/
│   │   │   │   │   ├── organization/           # thương hiệu, phòng ban, chức danh
│   │   │   │   │   ├── profile-fields/
│   │   │   │   │   ├── qr-management/
│   │   │   │   │   ├── templates/
│   │   │   │   │   ├── print/
│   │   │   │   │   ├── reports/
│   │   │   │   │   └── settings/
│   │   │   │   ├── (system)/                   # Super Admin
│   │   │   │   │   ├── companies/
│   │   │   │   │   ├── users/
│   │   │   │   │   ├── roles/
│   │   │   │   │   ├── system-templates/
│   │   │   │   │   └── audit-logs/
│   │   │   │   └── card/[token]/               # trang công khai (SSR)
│   │   │   └── layout.tsx
│   │   ├── components/   (ui, layout, forms, tables, cards, qr)
│   │   ├── features/     (auth, profiles, companies, employees, qr, templates, printing)
│   │   ├── i18n/         (routing.ts, request.ts)
│   │   ├── lib/          (api-client.ts, auth.ts, company-context.ts)
│   │   ├── hooks/
│   │   └── types/        (sinh từ OpenAPI bằng openapi-typescript)
│   ├── messages/         (vi.json, en.json)
│   ├── public/
│   └── Dockerfile
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          (config.py, security.py, logging.py, errors.py, i18n.py)
│   │   ├── db/            (base.py, session.py, mixins.py)
│   │   ├── api/
│   │   │   ├── deps.py    (current_user, company_context, require_permission)
│   │   │   └── v1/router.py
│   │   ├── modules/
│   │   │   ├── auth/          ├── users/          ├── companies/
│   │   │   ├── organization/  ├── memberships/    ├── rbac/
│   │   │   ├── profile_fields/├── profiles/       ├── qr/
│   │   │   ├── public_card/   ├── templates/      ├── exports/
│   │   │   ├── offboarding/   ├── audit/          └── storage/
│   │   │   #  mỗi module: models.py, schemas.py, repository.py, service.py, router.py
│   │   ├── rendering/     (HTML template danh thiếp, PDF qua Playwright)
│   │   └── worker/        (job PDF, job hết hạn QR, job dọn IP)
│   ├── migrations/        (Alembic)
│   ├── scripts/seed.py    (đọc mật khẩu demo từ env)
│   ├── tests/             (unit/, api/, security/ – test truy cập chéo)
│   ├── pyproject.toml
│   └── Dockerfile
│
├── nginx/nginx.conf
├── docs/                  (chính là bộ tài liệu Đợt 1 này)
├── docker-compose.yml
├── docker-compose.override.yml
├── docker-compose.prod.yml
├── .env.example
├── README.md
└── .gitignore
```
