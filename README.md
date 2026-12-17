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
| 2 | Dựng project, Docker, database | ✅ |
| 3 | Đăng nhập, phân quyền, công ty, nhân viên | ✅ |
| 4 | Hồ sơ, lịch sử phiên bản | ✅ |
| 5 | QR, trang công khai, nghỉ việc, cài đặt hệ thống | ✅ |
| 6 | Mẫu, xem trước, PDF, in hàng loạt, báo cáo | ✅ |

**Đợt 2 có:** compose 5 service (frontend, backend, worker, db, redis) + Nginx và sao lưu ở production;
migration đầu tiên tạo **toàn bộ 25 bảng lõi** kèm ràng buộc; dữ liệu tham chiếu (vai trò `EMPLOYEE`,
24 mã quyền); script seed (Super Admin + dữ liệu demo); `GET /api/v1/health`; Swagger `/api/docs`;
log JSON có `request_id`; định dạng lỗi thống nhất; worker ARQ với job xóa IP lượt quét sau 12 tháng;
khung i18n vi/en; layout dashboard; trang đăng nhập, quên mật khẩu, danh thiếp công khai ở dạng khung;
12 test tự động cho health, định dạng lỗi và các ràng buộc DB quan trọng.

**Đợt 3 có:** đăng nhập / đăng xuất / đăng xuất mọi thiết bị, refresh token xoay vòng (cookie httpOnly) có phát hiện
dùng lại, khóa tạm sau 10 lần sai mật khẩu, giới hạn tần suất đăng nhập theo IP (Redis), lịch sử đăng nhập;
Super Admin đặt lại mật khẩu hộ (mật khẩu tạm hiển thị 1 lần) và người dùng bị bắt tạo mật khẩu mới (API trả 423
cho tới khi đổi); email đăng nhập chỉ Super Admin đổi; khóa / vô hiệu hóa / đổi email / reset ⇒ thu hồi mọi phiên ngay.
RBAC ở backend với 2 vai trò (Super Admin, Nhân viên), công ty đang làm việc qua header `X-Company-Id`.
Quản lý công ty (thông tin, logo, màu thương hiệu, ngừng/kích hoạt), phòng ban (dạng cây), chức danh, thương hiệu,
tài khoản, nhân viên (tạo tài khoản mới hoặc liên kết tài khoản có sẵn vào nhiều công ty), vai trò/quyền,
nhật ký hoạt động, upload ảnh. Đổi phòng ban/chức danh/mã NV/tên công ty ⇒ danh thiếp tự có phiên bản mới
(`ORG_SYNC`). Giao diện tiếng Việt mặc định, có tiếng Anh. 46 test backend (phân quyền, truy cập chéo công ty,
luồng đăng nhập).

**Đã hoàn thành đủ 6 đợt theo lộ trình.**

## Chạy nhanh (môi trường dev)

Yêu cầu: Docker Desktop (hoặc Docker Engine + Compose v2).

```bash
cp .env.example .env          # rồi đổi các giá trị change-me-...
docker compose up -d --build  # lần đầu mất vài phút để build
docker compose exec backend python -m scripts.seed   # tạo Super Admin + dữ liệu demo
```

| Địa chỉ | Nội dung |
|---------|----------|
| http://localhost:3000 | Frontend (chưa đăng nhập ⇒ `/vi/login`; tài khoản lấy từ `SEED_SUPERADMIN_*` / `SEED_DEMO_PASSWORD`) |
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
| `QR_SCAN_IP_RETENTION_MONTHS` | Số tháng giữ IP lượt quét QR (mặc định 12; Super Admin đổi được ở Cài đặt hệ thống) |
| `PUBLIC_BASE_URL` | Địa chỉ gốc in trong QR: `<PUBLIC_BASE_URL>/card/<token>` (đổi được ở Cài đặt hệ thống) |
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

## Đăng nhập và phân quyền (Đợt 3)

| Thành phần | Cách làm |
|------------|----------|
| Mật khẩu | Argon2id; tối thiểu 8 ký tự, có chữ và số. Mật khẩu tạm 12 ký tự, chỉ trả về 1 lần |
| Access token | JWT HS256 15 phút, chỉ giữ trong bộ nhớ trình duyệt; mỗi request kiểm tra lại user, `token_version` và phiên trong DB |
| Refresh token | Cookie `dbc_refresh` (httpOnly, SameSite=Strict, Secure ở production), 14 ngày, xoay vòng mỗi lần refresh; DB chỉ lưu SHA-256 |
| Phát hiện dùng lại | Token cũ gửi lại sau 15 giây ⇒ thu hồi phiên (`REFRESH_TOKEN_REUSED`). Trong 15 giây ⇒ 409 `REFRESH_RACE` (2 tab refresh cùng lúc), client tự thử lại |
| Chống dò mật khẩu | 10 lần sai liên tiếp ⇒ khóa tạm 15 phút; tối đa 20 lần gọi `/auth/login` mỗi phút mỗi IP |
| Bắt đổi mật khẩu | `must_change_password` ⇒ mọi API trừ `/auth/me`, `/auth/change-password`, `/auth/logout*` trả 423 |
| Phân quyền | Super Admin (cờ `users.is_super_admin`) gọi được mọi API quản trị; Nhân viên nhận 403. Đường dẫn trộn ID công ty khác ⇒ 404 |
| Công ty đang làm việc | Header `X-Company-Id`; Nhân viên chỉ chọn công ty còn làm việc (khác ⇒ 403 `COMPANY_ACCESS_DENIED`) |
| Frontend | `proxy.ts` chuyển trang dashboard về `/login` khi chưa có cookie phiên (kiểm tra lạc quan); quyền thật luôn do backend quyết |

Cấu hình thêm (đều có mặc định, xem `backend/app/core/config.py`): `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`,
`LOGIN_MAX_FAILURES`, `LOGIN_LOCK_MINUTES`, `LOGIN_RATE_LIMIT_PER_MINUTE`, `MAX_UPLOAD_MB`.
Ở production, backend **từ chối khởi động** nếu `SECRET_KEY` ngắn hơn 32 ký tự hoặc còn giá trị mẫu `change-me...`.

### Ghi chú thiết kế phát sinh ở Đợt 3

1. Migration `0002_session_rotation` thêm `user_sessions.previous_token_hash`, `rotated_at` để phân biệt
   "2 tab refresh cùng lúc" với "refresh token bị đánh cắp".
2. `POST /auth/logout` dựa vào cookie refresh (không cần access token còn hạn) để luôn đăng xuất được.
3. Email chỉ đổi qua `PATCH /users/{id}/email`; `PATCH /users/{id}` và `PATCH /auth/me` từ chối trường `email` (422).
4. Super Admin không tự khóa / tự bỏ quyền của mình được, và hệ thống luôn còn ≥ 1 Super Admin (409 `LAST_SUPER_ADMIN`).
5. Đổi phòng ban/chức danh/mã NV của nhân viên, hoặc tên/tên hiển thị/địa chỉ công ty, tên phòng ban/chức danh/thương
   hiệu ⇒ hồ sơ liên quan có phiên bản mới `ORG_SYNC` (chỉ khi nhóm `business` thật sự đổi).
6. Nhân viên `TERMINATED` mất quyền ở công ty đó (không chọn được công ty, không thấy trong `/auth/me`); công ty
   `INACTIVE` bị ẩn với nhân viên. Xử lý QR/hồ sơ khi nghỉ việc (offboard) làm ở Đợt 4–5.
7. Màn hình "Cài đặt hệ thống" (thời gian lưu IP, giới hạn upload) chuyển sang Đợt 5 cùng báo cáo QR; hiện cấu hình
   qua biến môi trường.

## Hồ sơ danh thiếp và phiên bản (Đợt 4)

| Màn hình | Ai dùng | Nội dung |
|----------|---------|----------|
| `/my-cards` | Mọi người | Danh thiếp của tôi ở mọi công ty; nút tạo cho công ty chưa có hồ sơ |
| `/my-cards/new?company=` · `/my-cards/{id}/edit` | Nhân viên | Form 5 bước: Cá nhân → Công ty → Liên hệ → Bổ sung → Hiển thị & hoàn tất. Dữ liệu nhập dở lưu ở `localStorage` tới khi bấm Hoàn tất |
| `/my-cards/{id}` · `/profiles/{id}` | Chủ hồ sơ / Super Admin | Nội dung hiện tại, lịch sử phiên bản: xem, so sánh với bản hiện tại, khôi phục |
| `/profiles` | Super Admin | Hồ sơ của công ty đang chọn (lọc phòng ban, trạng thái, tìm kiếm), tạo hồ sơ hộ, bật/tắt công khai, quyền sửa, thương hiệu, khóa/lưu trữ |
| `/profile-fields` | Super Admin | Cấu hình trường theo công ty: bật/tắt, bắt buộc, hiện trên danh thiếp / trang QR, nhân viên được sửa, thứ tự, giá trị mặc định; thêm trường mới |

Quy tắc nghiệp vụ:

- Mỗi người tối đa **1 hồ sơ mỗi công ty** (`UNIQUE(membership_id)`, trùng ⇒ 409 `PROFILE_ALREADY_EXISTS`).
- **Không phê duyệt**: tạo xong là hồ sơ `ACTIVE`, công khai, QR `ACTIVE` (token 128 bit). Mỗi lần lưu tạo phiên bản mới
  bất biến và hiển thị ngay; QR giữ nguyên.
- Khóa lạc quan: `PUT /profiles/{id}` và khôi phục gửi `lock_version`; lệch ⇒ 409 `PROFILE_VERSION_CONFLICT`
  (`details.lock_version` là số mới nhất). Lưu mà không đổi gì ⇒ 422 `PROFILE_NO_CHANGES`.
- Nhóm `business` (công ty, thương hiệu, phòng ban, chức danh, mã NV, địa chỉ) luôn do hệ thống điền từ tổ chức,
  dữ liệu gửi lên bị bỏ qua. Khôi phục bản cũ cũng giữ `business` hiện tại.
- Kiểm tra dữ liệu theo cấu hình công ty: trường tắt bị bỏ, khóa lạ ⇒ `UNKNOWN_FIELD`, thiếu trường bắt buộc / sai định
  dạng (email, SĐT, URL http(s), lựa chọn, độ dài) ⇒ 422 `PROFILE_VALIDATION_FAILED` với `details.fields = {field_key: mã lỗi}`.
- Trường "nhân viên không được sửa": nhân viên gửi giá trị khác thì hệ thống giữ giá trị cũ (khi tạo: giá trị mặc định).
- Hiển thị từng trường (`visibility.{key}.card/public`): nhân viên tắt được, không bật được khi công ty đã tắt.
- Nhân viên sửa khi: là chủ hồ sơ, còn làm việc ở công ty, hồ sơ `ACTIVE` và `employee_can_edit = true`.
  Super Admin sửa mọi hồ sơ chưa `ARCHIVED`. Hồ sơ người khác ⇒ 404.

### Ghi chú thiết kế phát sinh ở Đợt 4

1. Migration `0003_profile_fields`: thêm `field_definitions.sort_order` và nạp 21 trường hệ thống theo
   `docs/database-design.md` mục 5. Họ tên luôn bật và bắt buộc (422 `FIELD_ALWAYS_REQUIRED`).
2. Trường mới (`POST /field-definitions`) dùng chung cho mọi công ty, mặc định bật và không bắt buộc; công ty nào không
   dùng thì tắt ở `/profile-fields`. Chưa có xóa trường để giữ nguyên dữ liệu các phiên bản cũ.
3. `GET /companies/{id}/profile-fields` trả kèm danh sách thương hiệu đang hoạt động để form chọn thương hiệu
   (nhân viên không gọi được API thương hiệu của Super Admin).
4. Nhân viên được chọn thương hiệu khi tạo/sửa hồ sơ (theo workflow W4); Super Admin đổi ở màn hình hồ sơ ⇒ phiên bản `ORG_SYNC`.
5. Chọn mẫu danh thiếp và xem trước 2 mặt (bước 4 của W4) chuyển sang Đợt 6 cùng module mẫu; `template_version_id` hiện để trống.

## QR, trang danh thiếp công khai, nghỉ việc (Đợt 5)

| Màn hình | Ai dùng | Nội dung |
|----------|---------|----------|
| `/card/{token}` | Bất kỳ ai quét QR | Danh thiếp công khai (SSR, không cần đăng nhập): nút Gọi, Email, Zalo, Website, Chỉ đường, **Lưu danh bạ** (vCard). Trang riêng cho QR tạm khóa / thu hồi / hết hạn / chưa kích hoạt / không hợp lệ / hồ sơ ngừng công khai / nhân viên đã nghỉ |
| Thẻ "Mã QR" ở `/my-cards/{id}` · `/profiles/{id}` | Chủ hồ sơ / Super Admin | Ảnh QR, đường dẫn công khai, tải PNG/SVG. Super Admin: kích hoạt, tạm khóa, thu hồi, cấp QR mới, hạn dùng, QR cũ, thống kê lượt quét kèm IP |
| `/qr-management` | Super Admin | QR của công ty đang chọn: lọc trạng thái, tìm kiếm, số lượt quét, lần quét gần nhất |
| Nút "Nghỉ việc" ở danh sách nhân viên | Super Admin | Chọn ngày, lý do và cách xử lý danh thiếp (spec 2.8); xem lịch sử xử lý |
| `/settings` | Super Admin | Cài đặt hệ thống: địa chỉ in trên QR, thông báo trang nhân viên đã nghỉ, liên hệ hỗ trợ, thời gian lưu IP, giới hạn upload |

Quy tắc nghiệp vụ:

- **Trạng thái QR độc lập với hồ sơ**: `INACTIVE`, `ACTIVE`, `SUSPENDED` (mở lại được), `EXPIRED`, `REVOKED` (vĩnh viễn).
  Mỗi hồ sơ tối đa 1 QR còn hiệu lực; cấp QR mới chỉ khi QR cũ đã thu hồi/hết hạn (409 `QR_STILL_LIVE`).
  Gia hạn QR đã hết hạn ⇒ QR hoạt động lại, **giữ nguyên đường dẫn đã in**. Chỉ Super Admin đổi trạng thái QR.
- Hết hạn kiểm tra trực tiếp theo `expires_at` (X10); worker còn đánh dấu `EXPIRED` mỗi 15 phút.
- Trang công khai theo thứ tự: token sai ⇒ `NOT_FOUND`; QR thu hồi/hết hạn/tạm khóa/chưa kích hoạt; hồ sơ chế độ
  "đã nghỉ" ⇒ `LEFT_COMPANY`; hồ sơ khóa / lưu trữ / tắt công khai / công ty ngừng hoạt động ⇒ `UNAVAILABLE`; còn lại hiện
  danh thiếp. Chỉ hiện trường **đang bật + công ty cho hiện trên trang QR + nhân viên không tắt + có giá trị**; mã nhân viên
  không bao giờ công khai; không trả UUID nội bộ. Trang có `noindex` và `Referrer-Policy: no-referrer`.
- **Lượt quét**: mỗi lần mở trang ghi `qr_scans` (IP, user agent, referer, kết quả `SHOWN`/`BLOCKED`/`LEFT_NOTICE`).
  Next.js chuyển tiếp `X-Real-IP` do Nginx đặt. Đổi ngôn ngữ trên trang (điều hướng phía client) không tính thêm lượt.
  Tải vCard không tính lượt. IP tự xóa sau 12 tháng (job 02:30 giờ VN), số lượt vẫn giữ.
- **Nghỉ việc** (`POST /companies/{id}/members/{member_id}/offboard`): chọn 1 hoặc nhiều trong
  `QR_REVOKE`, `QR_SUSPEND`, `SHOW_LEFT_NOTICE`, `QR_EXPIRE_ON` (kèm `qr_expires_at`), `ARCHIVE_PROFILE`, `REVOKE_EDIT`.
  Khóa QR ngay không đi cùng "giữ QR"/"duy trì QR" (422 `OFFBOARD_CONFLICTING_ACTIONS`). Bắt buộc lý do và ngày nghỉ.
  Chỉ tác động membership/hồ sơ/QR của công ty đó; ghi `offboarding_actions` + `audit_logs`; không xóa lịch sử.

### Ghi chú thiết kế phát sinh ở Đợt 5

1. Migration `0004_qr_public_settings`: bảng `system_settings` (khóa/giá trị JSONB, giá trị mặc định lấy từ biến môi
   trường) + 2 index cho job hết hạn QR và job xóa IP.
2. Nhân viên có danh thiếp không chuyển sang "Đã nghỉ việc" bằng form sửa được (422 `OFFBOARD_REQUIRED`) mà phải qua
   nút Nghỉ việc để chọn cách xử lý QR. Nhân viên chưa có danh thiếp vẫn đổi trạng thái như cũ.
3. Các phương án nghỉ việc áp dụng ngay khi xác nhận; "ngày nghỉ" ghi vào `memberships.end_date` và nhật ký.
4. Quay lại làm việc (X7): Super Admin đổi tình trạng về "Đang hoạt động" ⇒ hồ sơ cũ dùng lại, bỏ trang "đã nghỉ việc";
   QR, lưu trữ và quyền sửa mở lại thủ công ở trang hồ sơ (để Super Admin chủ động quyết định).
5. Màn hình báo cáo tổng hợp (`/reports`) chuyển sang Đợt 6; Đợt 5 có thống kê lượt quét theo từng hồ sơ và số lượt quét
   ở danh sách QR.
6. `GET /public/cards/{token}` luôn trả 200 kèm `state` để trang hiện đúng thông báo.

## Mẫu danh thiếp, PDF, in hàng loạt, báo cáo (Đợt 6)

| Màn hình | Ai dùng | Nội dung |
|----------|---------|----------|
| `/templates` | Super Admin | Thư viện mẫu: mẫu chung (4 mẫu hệ thống: Luxury Black & Gold, Corporate Blue, Minimal White, Modern Green) và mẫu riêng từng công ty; đặt mẫu mặc định cho công ty đang chọn |
| `/templates/{id}` | Super Admin | Sửa bản nháp với xem trước trực tiếp 2 mặt (khung cắt, vùng an toàn, bleed), phát hành phiên bản, lịch sử phiên bản, cấp mẫu chung cho công ty, ngừng dùng |
| Bước "Mẫu & xem trước" trong form hồ sơ · thẻ "Danh thiếp in" ở trang hồ sơ | Chủ hồ sơ / Super Admin | Chọn mẫu, xem trước 2 mặt bằng dữ liệu thật, đổi mẫu (**QR giữ nguyên**), tải PDF |
| `/print` | Super Admin | In hàng loạt: lọc công ty/phòng ban/chức danh, kiểm tra điều kiện (hồ sơ không đủ điều kiện kèm lý do), chọn mẫu ghi đè, bleed, dấu cắt; lịch sử xuất và tải lại |
| `/reports` | Super Admin | Tổng quan: hồ sơ, QR theo trạng thái, lượt quét theo ngày, mẫu đang dùng, hồ sơ được quét nhiều nhất, theo công ty |

Quy tắc nghiệp vụ:

- Mẫu là cấu hình khai báo (bố cục mặt trước/sau, màu, font, trường hiển thị, vị trí/cỡ/màu QR có kiểm tra độ tương phản).
  Một renderer HTML (đơn vị mm) dùng chung cho xem trước và PDF; dữ liệu luôn được escape.
- Phiên bản mẫu đã phát hành là bất biến; mỗi mẫu tối đa 1 bản nháp. Hồ sơ giữ phiên bản mẫu đã chọn; phát hành bản mới chỉ
  áp vào hồ sơ đang dùng mẫu đó khi chọn "Áp dụng cho hồ sơ đang dùng" (tạo phiên bản hồ sơ mới).
- Mẫu công ty được dùng = mẫu riêng của công ty + mẫu chung "cho mọi công ty" hoặc đã cấp. Hồ sơ không chọn mẫu sẽ dùng mẫu
  mặc định của công ty. Đổi mẫu tạo phiên bản hồ sơ `TEMPLATE_CHANGE`, không đổi QR.
- PDF: 90×54 mm, 2 mặt mỗi hồ sơ, vector (chữ + QR SVG) nên đạt ≥300 DPI, bleed 0–5 mm (mặc định 2), vùng an toàn 3 mm,
  tùy chọn dấu cắt. Render bằng Chromium headless (Playwright) với JS tắt, chặn mạng; ảnh nhúng từ `MEDIA_ROOT`.
- Xuất 1 hồ sơ chạy ngay trong request; xuất hàng loạt chạy ở worker (`render_export`, từng lô `EXPORT_CHUNK_SIZE`,
  tối đa `EXPORT_MAX_PROFILES`). File PDF lưu ở `PRIVATE_ROOT` (volume `private`), chỉ tải qua API có xác thực.
- Hồ sơ bị loại khi in kèm lý do: chưa có hồ sơ, nhân viên đã nghỉ, công ty ngừng hoạt động, hồ sơ lưu trữ/khóa/tắt công khai,
  chưa có phiên bản, thiếu QR hoặc QR không hoạt động, mẫu không còn dùng được.

### Ghi chú thiết kế phát sinh ở Đợt 6

1. Migration `0005_templates_exports`: thêm cột cho `card_templates`, `card_template_versions` (ghi chú, người tạo, 1 bản
   nháp/mẫu), `card_exports`/`card_export_items` (mẫu, kết quả, lỗi); `companies.default_template_id` thay
   `default_template_version_id` (mặc định luôn theo phiên bản mới nhất); seed 4 mẫu hệ thống.
2. Nhân viên tự tải PDF danh thiếp của mình cần quyền `export.own`, **mặc định chưa cấp** cho vai trò Nhân viên (Super Admin
   cấp ở màn hình vai trò). Nhân viên vẫn chọn/đổi mẫu và xem trước.
3. Image Docker backend cài Chromium headless shell + font Noto/Liberation/DejaVu (đủ tiếng Việt). Chạy test ngoài Docker:
   đặt `PDF_CHROMIUM_PATH` tới Chromium có sẵn.
   Thư mục `/app/media` và `/app/private` được tạo sẵn trong image và thuộc user `app`, để volume Docker gắn vào ghi được
   (trước đây ở môi trường dev chúng thuộc root nên lưu PDF báo `Permission denied`). Sau khi cập nhật, build lại:
   `docker compose up -d --build backend worker`. Nếu xuất PDF vẫn báo `Không lưu được file PDF`, sửa quyền volume cũ:
   `docker compose run --rm -u root backend chown -R app:app /app/media /app/private`.
4. Xem trước dùng `POST /templates/preview` trả HTML hoàn chỉnh, hiển thị trong iframe sandbox.

