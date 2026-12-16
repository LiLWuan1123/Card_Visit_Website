# Digital Business Card – Danh thiếp điện tử

Nền tảng quản lý danh thiếp điện tử và mã QR cho nhân viên của nhiều công ty trên **một domain chung**.
Ứng dụng dùng nội bộ, chỉ có **2 vai trò: Super Admin và Nhân viên**, **không có phê duyệt**
(hồ sơ tạo/sửa xong là công khai ngay, vẫn lưu lịch sử phiên bản).

| Lớp | Công nghệ |
|-----|-----------|
| Frontend | Next.js 16 (App Router) + TypeScript + Tailwind CSS 4, next-intl (vi mặc định / en) |
| Backend | FastAPI + Pydantic v2, SQLAlchemy 2 (async) + Alembic, structlog |
| Dữ liệu | PostgreSQL 16, Redis 7 (hàng đợi job ARQ, rate limit) |
| Hạ tầng | Docker Compose (dev + production), Nginx reverse proxy, sao lưu pg_dump hằng ngày |

Thiết kế chi tiết (kiến trúc, ERD, API, phân quyền, workflow) nằm trong [`docs/`](docs/README.md).

## Trạng thái theo lộ trình

| Đợt | Nội dung | Trạng thái |
|-----|----------|-----------|
| 1 | Phân tích, kiến trúc, ERD | ✅ `docs/` |
| 2 | Dựng project, Docker, database | ✅ bộ khung này |
| 3 | Đăng nhập, phân quyền, công ty, nhân viên | ⏳ |
| 4 | Hồ sơ, lịch sử phiên bản | ⏳ |
| 5 | QR, trang công khai | ⏳ |
| 6 | Mẫu, xem trước, PDF, in hàng loạt | ⏳ |

**Đợt 2 có:** compose 5 service (frontend, backend, worker, db, redis) + Nginx và sao lưu ở production;
migration đầu tiên tạo **toàn bộ 25 bảng lõi** kèm ràng buộc; dữ liệu tham chiếu (vai trò `EMPLOYEE`,
24 mã quyền); script seed (Super Admin + dữ liệu demo); `GET /api/v1/health`; Swagger `/api/docs`;
log JSON có `request_id`; định dạng lỗi thống nhất; worker ARQ với job xóa IP lượt quét sau 12 tháng;
khung i18n vi/en; layout dashboard; trang đăng nhập, quên mật khẩu, danh thiếp công khai ở dạng khung;
12 test tự động cho health, định dạng lỗi và các ràng buộc DB quan trọng.

**Chưa có (theo kế hoạch):** đăng nhập thật, phân quyền, CRUD (Đợt 3 trở đi).

## Chạy nhanh (môi trường dev)

Yêu cầu: Docker Desktop (hoặc Docker Engine + Compose v2).

```bash
cp .env.example .env          # rồi đổi các giá trị change-me-...
docker compose up -d --build  # lần đầu mất vài phút để build
docker compose exec backend python -m scripts.seed   # tạo Super Admin + dữ liệu demo
```

| Địa chỉ | Nội dung |
|---------|----------|
| http://localhost:3000 | Frontend (tự chuyển tới `/vi/dashboard`) |
| http://localhost:3000/en/dashboard | Giao diện tiếng Anh |
| http://localhost:8000/api/docs | Swagger UI |
| http://localhost:8000/api/v1/health | Kiểm tra API + DB + Redis + phiên bản migration |

Backend tự chạy `alembic upgrade head` mỗi lần khởi động. Ở dev, mã nguồn được mount vào container nên
sửa code là tự nạp lại (uvicorn `--reload`, `next dev`, worker `--watch`). Frontend chuyển `/api/*` sang
backend nên trình duyệt luôn gọi API cùng origin giống production.

### Lệnh thường dùng

```bash
# Migration
docker compose exec backend alembic upgrade head
docker compose exec backend alembic revision --autogenerate -m "mo ta thay doi"
docker compose exec backend alembic downgrade -1

# Seed (chạy lại nhiều lần an toàn, bản ghi đã có thì bỏ qua)
docker compose exec backend python -m scripts.seed

# Test và kiểm tra code backend (test tạo CSDL riêng <POSTGRES_DB>_test rồi xóa)
docker compose exec backend pytest
docker compose exec backend ruff check . && docker compose exec backend ruff format --check .

# Kiểm tra code frontend
docker compose exec frontend npm run lint
docker compose exec frontend npm run typecheck

# Xem log, vào psql
docker compose logs -f backend worker
docker compose exec db psql -U dbc dbc

# Dừng; thêm -v để xóa luôn dữ liệu
docker compose down
```

## Chạy production

```bash
cp .env.example .env   # APP_ENV=production, SECRET_KEY và mật khẩu DB mạnh, CORS_ORIGINS=[]
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec backend python -m scripts.seed
```

- Chỉ Nginx mở cổng (`HTTP_PORT`, mặc định 80): `/api/*` → FastAPI, `/media/*` → file upload, còn lại → Next.js.
- Gắn TLS tại Nginx (`nginx/nginx.conf`) hoặc đặt sau load balancer / Cloudflare.
- Swagger tắt ở production (bật bằng `ENABLE_DOCS=true` nếu cần).
- Service `pg-backup` chạy `pg_dump` mỗi 24 giờ vào volume `backups`, giữ `BACKUP_KEEP` bản (mặc định 14).
- Backend chạy gunicorn + uvicorn worker; container chạy bằng user không phải root.

## Biến môi trường

Xem đầy đủ trong [`.env.example`](.env.example). Quan trọng nhất:

| Biến | Ý nghĩa |
|------|---------|
| `APP_ENV` | `development` / `test` / `production` |
| `SECRET_KEY` | Bí mật ký JWT (dùng từ Đợt 3), bắt buộc |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Tài khoản PostgreSQL; `DATABASE_URL` của backend được ghép tự động |
| `CORS_ORIGINS` | Danh sách JSON origin gọi API trực tiếp (dev) |
| `QR_SCAN_IP_RETENTION_MONTHS` | Số tháng giữ IP lượt quét QR (mặc định 12) |
| `SEED_SUPERADMIN_EMAIL`, `SEED_SUPERADMIN_PASSWORD` | Tài khoản Super Admin tạo bởi seed |
| `SEED_DEMO_DATA`, `SEED_DEMO_PASSWORD` | Bật dữ liệu demo và mật khẩu chung cho tài khoản demo |

Không commit file `.env`; mật khẩu không được ghi cứng trong code.

### Dữ liệu demo (`SEED_DEMO_DATA=true`)

2 công ty (`ALPHA`, `BETA`) × 3 phòng ban × 3 chức danh, 8 nhân viên (3 người thuộc cả 2 công ty),
11 hồ sơ có phiên bản, QR ở các trạng thái `ACTIVE` / `SUSPENDED` / `EXPIRED` / `REVOKED`, 1 nhân viên
đã nghỉ (hiển thị "đã nghỉ việc"), 1 hồ sơ bị khóa, 1 hồ sơ lưu trữ, vài lượt quét QR có IP.
Email dạng `an.nguyen@example.com`, mật khẩu là `SEED_DEMO_PASSWORD`.

## Cấu trúc thư mục

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py              # tạo FastAPI app, middleware, router /api/v1
│   │   ├── core/                # config, logging, errors, middleware (request_id), security (Argon2id)
│   │   ├── db/                  # Base + naming convention, session async, mixins, uuid7, models.py (nạp mọi model)
│   │   ├── api/                 # deps.py, v1/router.py
│   │   ├── modules/<module>/    # mỗi module: models.py (+ schemas, repository, service, router ở các đợt sau)
│   │   └── worker/main.py       # ARQ WorkerSettings + job định kỳ
│   ├── migrations/              # Alembic (0001_initial = toàn bộ schema lõi)
│   ├── scripts/seed.py
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile               # target dev / prod
├── frontend/
│   ├── src/app/[locale]/        # (auth)/login, (auth)/forgot-password, (dashboard)/..., card/[token]
│   ├── src/components/layout/   # sidebar, topbar, chọn ngôn ngữ
│   ├── src/i18n/                # routing (vi mặc định), request, navigation
│   ├── src/lib/api.ts           # gọi API + kiểu lỗi chuẩn
│   ├── src/proxy.ts             # tự thêm tiền tố ngôn ngữ (/card/abc → /vi/card/abc)
│   ├── messages/                # vi.json, en.json
│   └── Dockerfile               # target dev / prod (standalone)
├── nginx/nginx.conf
├── docs/                        # bộ thiết kế Đợt 1 (bản 1.1)
├── docker-compose.yml           # cấu hình chung
├── docker-compose.override.yml  # dev (tự gộp khi chạy docker compose up)
├── docker-compose.prod.yml      # production
└── .env.example
```

## Quy ước

- **API**: prefix `/api/v1`; lỗi luôn có dạng
  `{"error": {"code": "...", "message": "...", "details": {}, "request_id": "..."}}`, `code` là khóa i18n ở frontend
  (`messages/*.json` → `Errors`). Mỗi response có header `X-Request-ID`.
- **DB**: khóa chính UUID v7; enum là `VARCHAR + CHECK`; bảng phạm vi công ty có `company_id`;
  không xóa cứng dữ liệu nghiệp vụ; bảng phiên bản và log chỉ thêm.
- **Thêm bảng/cột**: sửa `app/modules/<module>/models.py`, import model mới trong `app/db/models.py`,
  rồi `alembic revision --autogenerate` và đọc lại file migration trước khi commit.

## Ghi chú thiết kế phát sinh ở Đợt 2

Những điểm hiện thực hóa thiết kế Đợt 1, không đổi nghiệp vụ:

1. **Khớp `card_profiles` với membership**: dùng FK kép `(membership_id, user_id, company_id)` →
   `memberships(id, user_id, company_id)` thay cho trigger; DB tự chặn hồ sơ có `company_id` lệch membership.
2. **`card_profiles.current_version_id`** dùng FK kép `(id, current_version_id)` → `profile_versions(profile_id, id)`,
   nên không thể trỏ tới phiên bản của hồ sơ khác.
3. **Phòng ban cha** phải cùng công ty (FK kép `(company_id, parent_id)`).
4. **Mã hành động nghỉ việc** (`offboarding_actions.action`): `QR_REVOKE`, `QR_SUSPEND`, `SHOW_LEFT_NOTICE`,
   `QR_EXPIRE_ON`, `ARCHIVE_PROFILE`, `REVOKE_EDIT` (5 phương án của workflow W8, phương án 1 tách 2 mã).
5. **Kiểu trường động** (`field_definitions.field_type`): `TEXT`, `TEXTAREA`, `EMAIL`, `PHONE`, `URL`, `IMAGE`,
   `SELECT`, `MULTI_TEXT`, `LINKS` (có thể bổ sung ở Đợt 4 bằng migration).
6. **Quyền mặc định của vai trò `EMPLOYEE`**: `profile.own.create`, `profile.own.edit`, `qr.view_own`, `template.use`.
   `export.own` ("theo cấu hình") chưa gán, sẽ quyết định ở Đợt 6.
7. Job xóa IP lượt quét chạy 02:30 giờ Việt Nam hằng ngày, giữ lại bản ghi để vẫn đếm được số lượt.
