# Đợt 1 – Bộ thiết kế kỹ thuật: Digital Business Card

> Phiên bản 1.1 – 16/12/2026 (cập nhật: chỉ còn 2 vai trò Super Admin và Nhân viên). Kết quả Đợt 1 trong lộ trình 6 đợt: phân tích tài liệu, kiến trúc, ERD. **Chưa có code ứng dụng.**
> Bộ tài liệu này sẽ được đưa vào thư mục `docs/` của repository ở Đợt 2.

## Mục lục

| File | Nội dung (Phần XIII – Giai đoạn 1 của đặc tả) |
|------|-----------------------------------------------|
| `README.md` (file này) | Quyết định đã chốt, giả định, phạm vi từng đợt, vướng mắc còn lại |
| [`architecture.md`](architecture.md) | Module nghiệp vụ, sơ đồ kiến trúc, công nghệ, bảo mật, Docker, **cấu trúc thư mục** |
| [`database-design.md`](database-design.md) | **ERD**, ràng buộc, index, thay đổi so với đặc tả, **điểm xung đột dữ liệu** |
| [`api-specification.md`](api-specification.md) | **Danh sách API** theo module và đợt |
| [`permission-matrix.md`](permission-matrix.md) | Ma trận quyền 3 vai trò, quy tắc kiểm tra theo bản ghi, test bảo mật |
| [`workflows.md`](workflows.md) | **Workflow**: thêm NV, đăng nhập, reset mật khẩu, tạo/sửa hồ sơ, vòng đời QR, trang công khai, nghỉ việc, in ấn |

Các sơ đồ viết bằng Mermaid, xem được trực tiếp trên GitHub/GitLab hoặc VS Code (extension Markdown Preview Mermaid).

## 1. Tóm tắt phân tích

Hệ thống là nền tảng **đa công ty (multi-tenant theo `company_id`)** trên một cơ sở dữ liệu và một domain chung. Trục dữ liệu là:

```text
User (1 tài khoản/người) ──< Membership (1/người/công ty, có vai trò) ──○ Card Profile (tối đa 1)
                                                                          ├──< Profile Versions (bất biến)
                                                                          └──< QR Codes (1 QR hiệu lực) ──< QR Scans (IP)
```

Ba rủi ro lớn nhất và cách thiết kế xử lý:

1. **Rò rỉ dữ liệu giữa các công ty** → company context bắt buộc ở mọi API, repository luôn lọc `company_id`, FK kép `(company_id, id)` ở DB, bộ test truy cập chéo bắt buộc.
2. **Sửa hồ sơ làm mất lịch sử hoặc ghi đè nhau** → phiên bản bất biến + con trỏ `current_version_id` + khóa lạc quan `lock_version`.
3. **QR bị đoán hoặc vẫn hoạt động sau thu hồi** → token 128 bit ngẫu nhiên, trạng thái QR độc lập, trang công khai kiểm tra trạng thái và hạn dùng ở mỗi lượt truy cập.

## 2. Quyết định của chủ dự án (16/12/2026) – ghi đè đặc tả

| # | Câu hỏi | Quyết định | Ảnh hưởng thiết kế |
|---|---------|-----------|--------------------|
| 1 | Số hồ sơ mỗi nhân viên | Tối đa **1 hồ sơ mỗi công ty**, nhiều hồ sơ qua nhiều công ty | `UNIQUE(card_profiles.membership_id)` |
| 2–4 | Phê duyệt | **Không phê duyệt**. Hồ sơ tạo xong dùng và công khai ngay | Bỏ module Approvals, trạng thái Pending/Rejected/…, `approval_logs`; bỏ vai trò Quản lý |
| – | Vai trò | App dùng nội bộ: **chỉ Super Admin và Nhân viên**, bỏ Admin công ty | Mọi thao tác quản trị (công ty, nhân viên, QR, mẫu, in, đặt lại mật khẩu, đổi email) do Super Admin làm; xem `permission-matrix.md` |
| 5 | Đánh dấu giả định | Có | Xem mục 3 |
| 6 | Đổi email đăng nhập | Người dùng không tự đổi; chỉ Super Admin đổi | `PATCH /auth/me` không nhận email; `PATCH /users/{id}/email` cho Super Admin |
| 7 | Giả định 11.2 | Xác nhận | Xem mục 3 |
| 8 | Lượt truy cập QR | Lưu, **kèm IP**; IP giữ 12 tháng rồi tự xóa (giữ số lượt) | Bảng `qr_scans`, job dọn IP hằng ngày |
| 9 | Quên mật khẩu | Super Admin đặt lại hộ; lần đăng nhập sau bắt tạo mật khẩu mới | `must_change_password`, không cần SMTP |
| 10 | (mặc định) | Theo đề xuất | |
| 11 | Ngôn ngữ | **Tiếng Việt mặc định**, chuyển được sang tiếng Anh. Nội dung danh thiếp chỉ một ngôn ngữ | next-intl, `users.preferred_locale`; `positions.name_en` chừa sẵn để mở rộng |
| 12 | Domain | **Một domain chung** | Nginx định tuyến `/api` và frontend cùng origin |
| – | Sửa hồ sơ đang công khai | Hiện ngay, vẫn lưu lịch sử phiên bản | Workflow W5 |

## 3. Giả định thiết kế (đặc tả mục 11.2) – trạng thái

| # | Giả định | Trạng thái |
|---|----------|-----------|
| 1 | Email là định danh đăng nhập duy nhất | ✅ Xác nhận |
| 2 | Mỗi hồ sơ có một QR hoạt động tại một thời điểm | ✅ Xác nhận (partial unique index) |
| 3 | QR giữ nguyên qua các lần cập nhật | ✅ Xác nhận |
| 4 | Phiên bản chờ duyệt không làm mất bản công khai | ⚪ Không còn áp dụng (không phê duyệt) |
| 5 | Đổi mẫu không đổi QR | ✅ Xác nhận |
| 6 | Mẫu đã dùng được quản lý version | ✅ Xác nhận |
| 7 | Hồ sơ chưa duyệt không được công khai | 🔁 Thay bằng: hồ sơ công khai ngay khi tạo; Super Admin tắt được bằng `is_public` / khóa QR |
| 8 | Lịch sử không xóa cứng | ✅ Xác nhận |
| 9 | Mỗi công ty cấu hình trường riêng | ✅ Xác nhận |
| 10 | Super Admin quản lý mẫu chung | ✅ Xác nhận |

### Giả định mới do Đợt 1 đề xuất (đã áp dụng, có thể đổi sau)

| # | Giả định | Lý do |
|---|----------|-------|
| G1 | Công ty, phòng ban, chức danh, mã NV trên danh thiếp lấy từ dữ liệu Super Admin nhập, nhân viên không tự sửa | Đảm bảo đúng thông tin chính thức của từng công ty |
| G2 | Super Admin đổi phòng ban/chức danh ⇒ danh thiếp tự cập nhật (tạo phiên bản mới) | Không phê duyệt nên cập nhật ngay là nhất quán |
| G3 | Không có "bản nháp" trên server; wizard lưu tạm ở trình duyệt | Không còn quy trình duyệt |
| G4 | Nhân viên quay lại công ty cũ dùng lại hồ sơ và QR cũ (nếu chưa thu hồi) | Giữ quy tắc 1 hồ sơ/công ty |
| G5 | Mặc định QR không có ngày hết hạn | Đặt khi cần (ví dụ xử lý nghỉ việc) |
| G6 | Hệ thống luôn còn ít nhất 1 Super Admin | Tránh mất quyền quản trị |
| G7 | Thêm nhân viên bằng email đã có tài khoản ⇒ liên kết tài khoản đó, không tạo mới | Một người một tài khoản |

## 4. Phạm vi từng đợt (theo `preview.webp`)

| Đợt | Nội dung | Kết quả | Module |
|-----|----------|---------|--------|
| 1 | Phân tích, kiến trúc, ERD | Bộ thiết kế kỹ thuật (bộ tài liệu này) | – |
| 2 | Dựng project, Docker, database | Bộ khung chạy được: compose (frontend, backend, worker, db, redis), migration đầu tiên toàn bộ schema lõi, `/health`, Swagger, logging, error handling, khung i18n vi/en, layout dashboard trống | hạ tầng |
| 3 | Đăng nhập, phân quyền, công ty, nhân viên | Nền tảng quản trị | M1–M5, M14, audit |
| 4 | Hồ sơ, version (~~phê duyệt~~) | Nghiệp vụ cốt lõi: trường động, tạo/sửa hồ sơ, lịch sử, khôi phục, so sánh phiên bản | M6, M7, một phần M12 |
| 5 | QR, trang công khai | Danh thiếp điện tử: QR, lượt quét, trang công khai, vCard, trang lỗi/nghỉ việc | M8, M9, M12 |
| 6 | Mẫu, xem trước, PDF, in hàng loạt | Hoàn thiện sản phẩm: 4 mẫu concept, render, PDF, báo cáo | M10, M11, M13 |

Seed data (Đợt 2–3): 1 Super Admin, 2 công ty × 3 phòng ban, chức danh, 5–10 nhân viên (vài người thuộc 2 công ty), hồ sơ ở các trạng thái ACTIVE/LOCKED/ARCHIVED, QR ở các trạng thái. Mật khẩu demo đọc từ biến môi trường. ("2 quản lý" và "1 Admin mỗi công ty" trong đặc tả bỏ vì không còn các vai trò này.)

## 5. Điểm trong đặc tả đã được điều chỉnh vì mâu thuẫn với quyết định

- Mục 1.3, 3.2 (Admin công ty) và 3.3 (Quản lý): gộp toàn bộ quyền quản trị về Super Admin.
- Mục 1.4, 2.5, 2.6, 6.2 (màn hình 12), 6.3 (màn hình 20–21), 8.5, Nhóm D test, quy tắc "không để NV chưa duyệt công khai": bỏ phần phê duyệt.
- Mục 2.4: bỏ cấu hình "cần quản lý phê duyệt khi thay đổi" của từng trường.
- Mục 6.1 + 8.1: bỏ quên/đặt lại mật khẩu qua email; thêm màn hình "Tạo mật khẩu mới".
- Mục 4.1: gộp/bỏ một số bảng, chi tiết tại `database-design.md` mục 4.
- Tiêu chí nghiệm thu 11 ("gửi duyệt và phê duyệt") thay bằng "tạo, sửa hồ sơ và xem lịch sử phiên bản".

## 6. Vướng mắc còn lại

Không còn. Các câu hỏi đã được chốt ngày 16/12/2026:
- Đặt lại mật khẩu và đổi email: chỉ Super Admin (app dùng nội bộ, bỏ vai trò Admin công ty).
- Nội dung danh thiếp một ngôn ngữ; tiếng Anh chỉ áp dụng cho giao diện.
- IP lượt quét QR lưu 12 tháng rồi tự xóa.
