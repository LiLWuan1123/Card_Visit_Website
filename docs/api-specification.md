# Danh sách API – Digital Business Card

> Đợt 1 – Phiên bản 1.0 – 16/12/2026. Prefix `/api/v1`. Tài liệu OpenAPI/Swagger tự sinh tại `/api/docs` (chỉ bật ở dev hoặc sau đăng nhập Super Admin ở production).

## Quy ước

- **Xác thực**: `Authorization: Bearer <access_token>`; refresh token trong cookie httpOnly.
- **Công ty đang làm việc**: header `X-Company-Id` để lọc dữ liệu theo công ty đang chọn (Super Admin chọn bất kỳ công ty nào; Nhân viên chỉ chọn công ty mình đang làm việc).
- **Ngôn ngữ**: `Accept-Language: vi|en` (thông báo lỗi trả cả `code` để frontend tự dịch).
- **Danh sách**: `?page=&page_size=&sort=&q=` + bộ lọc riêng; trả `{items, page, page_size, total}`.
- **Lỗi**: `{error: {code, message, details, request_id}}`. 401 chưa đăng nhập, 403 thiếu quyền, 404 không tồn tại **hoặc khác công ty**, 409 xung đột, 422 dữ liệu không hợp lệ, 423 phải đổi mật khẩu, 429 quá giới hạn.
- **Phạm vi**: S = Super Admin (quản trị toàn bộ), U = Nhân viên, chỉ trên dữ liệu của chính mình (kiểm tra theo bản ghi), P = công khai. Hệ thống chỉ có 2 vai trò: Super Admin và Nhân viên.
- **Đợt**: đợt dự kiến hiện thực.

## 1. Auth (Đợt 3)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| POST | `/auth/login` | P | Email + mật khẩu. Trả access token + set cookie refresh. Nếu `must_change_password` ⇒ trả `password_change_required: true` và token chỉ dùng được cho `/auth/change-password` |
| POST | `/auth/refresh` | P | Xoay vòng refresh token |
| POST | `/auth/logout` | U | Thu hồi phiên hiện tại |
| POST | `/auth/logout-all` | U | Thu hồi mọi phiên |
| POST | `/auth/change-password` | U | Đổi mật khẩu (bắt buộc sau khi Super Admin reset; nhập mật khẩu hiện tại) |
| GET | `/auth/me` | U | Thông tin người dùng, `is_super_admin`, danh sách công ty + vai trò + quyền, ngôn ngữ |
| PATCH | `/auth/me` | U | Sửa tên, SĐT, ảnh đại diện, `preferred_locale`. **Không** đổi được email |

`/auth/forgot-password` và `/auth/reset-password` của đặc tả **không làm** (quyết định #9): trang "Quên mật khẩu" chỉ hướng dẫn liên hệ Super Admin.

## 2. Users (Đợt 3)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| GET | `/users` | S | Danh sách toàn hệ thống |
| POST | `/users` | S | Tạo tài khoản (mật khẩu tạm, `must_change_password=true`) |
| GET | `/users/{id}` | S | Chi tiết, kèm các membership |
| PATCH | `/users/{id}` | S | Sửa thông tin (gồm email ⇒ thu hồi phiên) |
| PATCH | `/users/{id}/status` | S | Khóa / mở / vô hiệu hóa ⇒ thu hồi phiên |
| POST | `/users/{id}/reset-password` | S | Đặt mật khẩu tạm, bật `must_change_password`, thu hồi phiên. Trả mật khẩu tạm **một lần** |
| PATCH | `/users/{id}/email` | S | Đổi email đăng nhập ⇒ thu hồi phiên |
| GET | `/users/{id}/login-history` | S | Lịch sử đăng nhập |
| GET | `/users/lookup?email=` | S | Kiểm tra email đã có tài khoản chưa để liên kết vào công ty |

Đặt lại mật khẩu và đổi email chỉ Super Admin thực hiện (đã chốt 16/12/2026).

## 3. Companies & tổ chức (Đợt 3)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| GET | `/companies` | S / U | Super Admin: tất cả; người khác: công ty mình thuộc |
| POST | `/companies` | S | Tạo công ty |
| GET | `/companies/{id}` | S | Chi tiết |
| PATCH | `/companies/{id}` | S | Sửa thông tin, logo, cấu hình thương hiệu |
| PATCH | `/companies/{id}/status` | S | Kích hoạt / ngừng |
| GET POST | `/companies/{id}/brands` | S | Danh sách / thêm thương hiệu |
| PATCH | `/companies/{id}/brands/{brand_id}` | S | Sửa / ngừng |
| GET POST | `/companies/{id}/departments` | S | Danh sách (dạng cây) / thêm |
| PATCH | `/companies/{id}/departments/{dept_id}` | S | Sửa / ngừng |
| GET POST | `/companies/{id}/positions` | S | Danh sách / thêm |
| PATCH | `/companies/{id}/positions/{pos_id}` | S | Sửa / ngừng |

## 4. Memberships – nhân viên trong công ty (Đợt 3)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| GET | `/companies/{id}/members` | S | Danh sách nhân viên, lọc phòng ban/chức danh/trạng thái |
| POST | `/companies/{id}/members` | S | Thêm nhân viên: tạo tài khoản mới **hoặc** liên kết tài khoản có sẵn theo email |
| GET | `/companies/{id}/members/{member_id}` | S | Chi tiết |
| PATCH | `/companies/{id}/members/{member_id}` | S | Đổi phòng ban, chức danh, mã NV, ngày ⇒ tự tạo phiên bản hồ sơ `ORG_SYNC` |
| PATCH | `/companies/{id}/members/{member_id}/role` | S | Dự phòng cho vai trò mở rộng sau này (hiện membership luôn là Nhân viên) |
| POST | `/companies/{id}/members/{member_id}/offboard` | S | Xử lý nghỉ việc (Đợt 5), body: `{ actions: [...], reason, effective_date, qr_expires_at? }` |
| GET | `/companies/{id}/members/{member_id}/offboarding` | S | Lịch sử xử lý nghỉ việc (Đợt 5) |

## 5. RBAC (Đợt 3)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| GET | `/roles` | S | Danh sách vai trò |
| GET | `/permissions` | S | Danh sách quyền |
| PUT | `/roles/{id}/permissions` | S | Gán quyền cho vai trò |

## 6. Profile fields – cấu hình trường (Đợt 4)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| GET | `/field-definitions` | S | Định nghĩa trường toàn hệ thống |
| POST / PATCH | `/field-definitions[/{id}]` | S | Thêm/sửa định nghĩa |
| GET | `/companies/{id}/profile-fields` | S, U | Cấu hình hiệu lực của công ty (định nghĩa + thiết lập), frontend dùng để dựng form |
| PUT | `/companies/{id}/profile-fields` | S | Lưu cấu hình (bật/tắt, bắt buộc, hiển thị card/trang QR, NV được sửa, thứ tự, mặc định) |

## 7. Profiles – hồ sơ danh thiếp (Đợt 4)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| GET | `/me/profiles` | U | Hồ sơ của tôi ở mọi công ty (kèm trạng thái QR) |
| GET | `/me/profile-options` | U | Các công ty tôi **chưa** có hồ sơ (để tạo mới) |
| GET | `/profiles` | S | Danh sách hồ sơ trong công ty, lọc phòng ban/chức danh/trạng thái |
| POST | `/profiles` | S, U | Tạo hồ sơ cho chính mình (hoặc Super Admin tạo hộ `user_id`). Tạo phiên bản 1 + QR ACTIVE, **công khai ngay** |
| GET | `/profiles/{id}` | S, U | Chi tiết + phiên bản hiện tại |
| PUT | `/profiles/{id}` | S, U | Lưu chỉnh sửa ⇒ tạo phiên bản mới, hiển thị ngay. Body có `lock_version` |
| PATCH | `/profiles/{id}/settings` | S | `is_public`, `employee_can_edit`, `brand_id` |
| PATCH | `/profiles/{id}/status` | S | Khóa / mở / lưu trữ |
| PUT | `/profiles/{id}/template` | S, U | Đổi mẫu ⇒ phiên bản mới, QR giữ nguyên |
| GET | `/profiles/{id}/versions` | S, U | Lịch sử phiên bản |
| GET | `/profiles/{id}/versions/{version_id}` | S, U | Xem một phiên bản |
| GET | `/profiles/{id}/versions/compare?from=&to=` | S, U | So sánh 2 phiên bản |
| POST | `/profiles/{id}/versions/{version_id}/restore` | S, U | Khôi phục = tạo phiên bản mới từ bản cũ |
| GET | `/profiles/{id}/preview?side=front|back&template_version_id=` | S, U | HTML/PNG xem trước (Đợt 6) |

Endpoint `/profiles/{id}/submit` và nhóm `/approvals/*` của đặc tả **bị bỏ** (không phê duyệt).

## 8. QR (Đợt 5)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| GET | `/qr` | S | Danh sách QR trong công ty (`X-Company-Id`), lọc `status`, `q`, `include_history` |
| GET | `/profiles/{id}/qr` | S, U | QR hiệu lực của hồ sơ + URL công khai |
| GET | `/profiles/{id}/qr/image?format=png|svg&size=` | S, U | Ảnh QR |
| POST | `/profiles/{id}/qr/activate` | S | INACTIVE/SUSPENDED → ACTIVE |
| POST | `/profiles/{id}/qr/suspend` | S | → SUSPENDED (có lý do) |
| POST | `/profiles/{id}/qr/revoke` | S | → REVOKED (không quay lại được) |
| POST | `/profiles/{id}/qr/reissue` | S | Cấp QR mới (token mới) khi QR cũ đã REVOKED/EXPIRED |
| PATCH | `/profiles/{id}/qr/expiry` | S | Đặt/bỏ ngày hết hạn (gia hạn QR đã hết hạn ⇒ ACTIVE, giữ token) |
| GET | `/profiles/{id}/qr/scans` | S | Thống kê lượt quét (có IP) |

Nhân viên xem được QR của mình qua `GET /profiles/{id}/qr` và ảnh QR; chỉ Super Admin đổi trạng thái QR.

## 9. Public card (Đợt 5) – không cần đăng nhập

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/public/cards/{token}` | Luôn 200: `{state, card?, notice?, support_contact?}`; `state` ∈ `ACTIVE`, `INACTIVE`, `SUSPENDED`, `REVOKED`, `EXPIRED`, `LEFT_COMPANY`, `UNAVAILABLE`, `NOT_FOUND`. Chỉ trường công khai. Ghi `qr_scans` (IP, user agent, referer) trừ khi `?track=false`. Không trả UUID nội bộ |
| GET | `/public/cards/{token}/vcard` | Tải file `.vcf` để lưu danh bạ |

Trang frontend: `/{locale}/card/{token}` (đường dẫn in trên QR dùng `/card/{token}`, middleware tự chọn ngôn ngữ).

## 10. Templates (Đợt 6)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| GET | `/templates` | S | Thư viện mẫu (lọc `scope`, `company_id`, `status`) |
| POST | `/templates` | S | Tạo mẫu chung (`SYSTEM`) hoặc mẫu riêng một công ty (`COMPANY`), kèm bản nháp v1 |
| GET / PATCH | `/templates/{id}` | S | Chi tiết (phiên bản hiện tại, bản nháp, lịch sử, công ty được cấp) / sửa tên, mô tả, trạng thái, `available_to_all` |
| POST | `/templates/{id}/versions` | S | Tạo bản nháp từ phiên bản hiện tại (409 `TEMPLATE_DRAFT_EXISTS`) |
| PUT / DELETE | `/templates/{id}/versions/{v}` | S | Sửa / bỏ bản nháp (bản đã phát hành bất biến) |
| POST | `/templates/{id}/versions/{v}/publish` | S | Phát hành; `apply_to_profiles=true` ⇒ hồ sơ đang dùng mẫu chuyển sang bản mới |
| PUT | `/templates/{id}/grants` | S | Cấp mẫu chung cho các công ty |
| GET | `/companies/{id}/templates` | S, U | Mẫu công ty được dùng (mẫu riêng + mẫu chung đã cấp) và mẫu mặc định |
| PUT | `/companies/{id}/default-template` | S | Đặt mẫu mặc định |
| POST | `/templates/preview` | S, U | HTML xem trước 2 mặt cho hồ sơ / dữ liệu form / dữ liệu mẫu; `config` (bản nháp) chỉ Super Admin |
| PUT | `/profiles/{id}/template` | S, U | Đổi mẫu hồ sơ (phiên bản `TEMPLATE_CHANGE`, QR không đổi) |

## 11. Exports – in ấn (Đợt 6)

| Method | Endpoint | Phạm vi | Mô tả |
|--------|----------|---------|-------|
| POST | `/exports/cards/check` | S | Kiểm tra trước theo `profile_ids` hoặc bộ lọc công ty/phòng ban/chức danh: đủ/không đủ điều kiện + lý do |
| POST | `/exports/cards` | S | Tạo lần xuất (`SINGLE` chạy ngay, `BATCH` qua worker); mẫu ghi đè, `bleed_mm`, `crop_marks` |
| GET | `/exports` | S | Lịch sử xuất |
| GET | `/exports/{id}` | S | Trạng thái + từng dòng (bỏ qua kèm lý do) |
| GET | `/exports/{id}/download` | S | Tải PDF |
| GET | `/me/profiles/{id}/pdf` | U | Nhân viên tải danh thiếp của mình (cần quyền `export.own`) |

## 12. Audit, báo cáo, hệ thống

| Method | Endpoint | Phạm vi | Đợt | Mô tả |
|--------|----------|---------|-----|-------|
| GET | `/audit-logs` | S | 3+ | Nhật ký (lọc thực thể, người, thời gian) |
| GET | `/reports/overview` | S | 6 | Số hồ sơ, QR theo trạng thái, lượt quét theo ngày (`days` 7–365, lọc `company_id`), mẫu đang dùng, top hồ sơ |
| GET | `/dashboard` | S, U | 3+ | Số liệu dashboard theo vai trò |
| POST | `/uploads/images` | U | 3 | Upload ảnh (avatar, logo), trả đường dẫn |
| GET / PATCH | `/system/settings` | S | 5 | Cấu hình toàn cục: `public_base_url`, `qr_scan_ip_retention_months`, `max_upload_mb`, `left_company_message`, `support_contact` |
| GET | `/health` | P | 2 | Kiểm tra API + DB |
