# Ma trận phân quyền – Digital Business Card

> Đợt 1 – Phiên bản 1.1 – 16/12/2026. Ứng dụng dùng nội bộ nên chỉ có **2 vai trò** (đã bỏ vai trò Quản lý và Admin công ty theo quyết định của chủ dự án):
> - **Super Admin**: quản trị toàn bộ hệ thống và mọi công ty (cờ `users.is_super_admin`).
> - **Nhân viên** (`EMPLOYEE`): theo từng công ty qua `memberships`, chỉ thao tác trên dữ liệu của chính mình.
>
> Khách truy cập không đăng nhập. Bảng `roles`/`permissions` vẫn được giữ để sau này thêm vai trò (ví dụ Admin công ty) mà không phải đổi schema.

Một người có thể vừa là Super Admin vừa có membership (và hồ sơ danh thiếp) ở một hoặc nhiều công ty. Với Nhân viên, quyền tính theo **công ty đang làm việc** (`X-Company-Id`).

## 1. Danh sách mã quyền

| Mã quyền | Mô tả | Super Admin | Nhân viên |
|----------|-------|:-:|:-:|
| `system.company.manage` | Tạo/sửa/ngừng công ty, thông tin thương hiệu | ✓ | |
| `system.user.manage` | Tạo, sửa, khóa/mở tài khoản | ✓ | |
| `system.user.reset_password` | Đặt lại mật khẩu | ✓ | |
| `system.user.change_email` | Đổi email đăng nhập | ✓ | |
| `system.role.manage` | Vai trò & quyền | ✓ | |
| `system.settings.manage` | Cấu hình toàn cục (thời gian lưu IP, upload…) | ✓ | |
| `system.audit.view` | Nhật ký hoạt động | ✓ | |
| `org.manage` | Thương hiệu, phòng ban, chức danh | ✓ | |
| `member.manage` | Thêm/liên kết nhân viên vào công ty, sửa phòng ban/chức danh | ✓ | |
| `member.offboard` | Xử lý nghỉ việc | ✓ | |
| `field.configure` | Cấu hình trường hồ sơ | ✓ | |
| `profile.view_any` / `profile.edit_any` | Xem, sửa mọi hồ sơ | ✓ | |
| `profile.manage` | Khóa/mở/lưu trữ, bật tắt công khai & quyền sửa | ✓ | |
| `profile.own.create` | Tạo hồ sơ của mình (1/công ty) | ✓ \*\* | ✓ |
| `profile.own.edit` | Sửa hồ sơ của mình (khi `employee_can_edit`) | ✓ \*\* | ✓ |
| `qr.view_own` | Xem/tải QR của mình | ✓ \*\* | ✓ |
| `qr.manage` | Kích hoạt/tạm khóa/thu hồi/cấp lại QR, hạn dùng | ✓ | |
| `qr.scan_stats` | Thống kê lượt quét (có IP) | ✓ | |
| `template.manage` | Mẫu chung, mẫu riêng công ty, cấp quyền mẫu, mẫu mặc định | ✓ | |
| `template.use` | Chọn mẫu được phép cho hồ sơ của mình | ✓ | ✓ |
| `export.manage` | In/xuất PDF hàng loạt | ✓ | |
| `export.own` | Tải PDF danh thiếp của mình | ✓ | theo cấu hình |
| `report.view` | Báo cáo | ✓ | |

\*\* Khi Super Admin có membership ở công ty đó.

## 2. Quy tắc kiểm tra theo bản ghi

| Tình huống | Kết quả |
|-----------|---------|
| Nhân viên gọi bất kỳ API quản trị nào | 403 |
| Nhân viên mở hồ sơ của người khác cùng công ty (kể cả đổi `profile_id` trên URL) | 403 |
| Nhân viên mở hồ sơ thuộc công ty mình không làm việc | 404 |
| Nhân viên gửi `X-Company-Id` của công ty không có membership | 403 `COMPANY_ACCESS_DENIED` |
| Membership `TERMINATED` | Mất quyền ở công ty đó; công ty khác không ảnh hưởng |
| Nhân viên sửa trường `employee_can_edit = false` hoặc nhóm `business` | 422 `FIELD_NOT_EDITABLE` (kiểm tra ở backend, không chỉ ẩn ô) |
| Hồ sơ `employee_can_edit = false`, `LOCKED` hoặc `ARCHIVED` | Nhân viên chỉ xem; Super Admin mở lại được |
| Tài khoản `LOCKED`/`DISABLED` | Đăng nhập bị từ chối, mọi phiên bị thu hồi |
| `must_change_password = true` | Mọi API trừ `/auth/change-password`, `/auth/logout`, `/auth/me` trả 423 |
| Super Admin tự bỏ quyền Super Admin của mình / hệ thống còn 0 Super Admin | 409 `LAST_SUPER_ADMIN` |

## 3. Bộ test bảo mật bắt buộc (Phần IX đặc tả, điều chỉnh theo 2 vai trò)

1. Nhân viên công ty A gọi `GET /profiles/{id_hồ_sơ_B}` ⇒ 404 (không có membership ở B) hoặc 403 (có membership ở B nhưng không phải hồ sơ của mình).
2. Nhân viên gọi `PATCH /companies/{id}`, `POST /companies/{id}/members`, `POST /profiles/{id}/qr/revoke` ⇒ 403.
3. Nhân viên đổi `profile_id` trên URL sang hồ sơ đồng nghiệp ⇒ 403.
4. Không có token gọi API quản trị ⇒ 401; truy cập trang dashboard ⇒ chuyển về `/login`.
5. Mở `/card/{token}` của QR đã REVOKED ⇒ trang "QR không còn hiệu lực", không trả dữ liệu hồ sơ.
6. Nhân viên gửi trường bị khóa trong body `PUT /profiles/{id}` ⇒ 422.
7. Nhân viên nghỉ ở A ⇒ QR và hồ sơ ở B vẫn ACTIVE.
