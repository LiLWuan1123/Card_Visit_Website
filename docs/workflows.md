# Workflow nghiệp vụ – Digital Business Card

> Đợt 1 – Phiên bản 1.0 – 16/12/2026. Đã áp dụng quyết định: **không phê duyệt**, hồ sơ công khai ngay, mỗi người tối đa 1 hồ sơ mỗi công ty.

## W1. Super Admin thêm nhân viên vào công ty

```mermaid
flowchart TD
    A[Super Admin nhập email + thông tin NV] --> B{Email đã có tài khoản?}
    B -- Chưa --> C[Tạo user mới<br/>mật khẩu tạm, must_change_password = true]
    B -- Rồi --> D{Đã có membership ở công ty này?}
    D -- Rồi --> E[Báo lỗi MEMBER_ALREADY_EXISTS]
    D -- Chưa --> F[Liên kết tài khoản sẵn có<br/>không đổi mật khẩu, không thấy dữ liệu công ty khác]
    C --> G[Tạo membership: phòng ban, chức danh, mã NV, vai trò, ngày bắt đầu]
    F --> G
    G --> H[Ghi audit_logs]
    H --> I[Super Admin trao mật khẩu tạm cho NV<br/>nếu là tài khoản mới]
```

Không cần máy chủ email ở giai đoạn đầu: "gửi thông tin kích hoạt" = Super Admin trao mật khẩu tạm; lần đăng nhập đầu tiên bắt buộc đổi mật khẩu.

## W2. Đăng nhập, bắt đổi mật khẩu, chọn công ty

```mermaid
flowchart TD
    A[Nhập email + mật khẩu] --> B{Rate limit / tài khoản bị khóa?}
    B -- Có --> X[Từ chối, ghi login_history]
    B -- Không --> C{Mật khẩu đúng?}
    C -- Sai --> D[failed_login_count++<br/>quá 10 lần: khóa tạm 15 phút] --> X
    C -- Đúng --> E{must_change_password?}
    E -- Có --> F[Màn hình Tạo mật khẩu mới] --> G[Lưu hash mới, tắt cờ,<br/>thu hồi phiên cũ, cấp phiên mới]
    E -- Không --> H[Cấp access + refresh token]
    G --> H
    H --> I{Số công ty còn hiệu lực}
    I -- 0 và không phải Super Admin --> J[Trang thông báo chưa thuộc công ty nào]
    I -- 1 --> K[Vào dashboard công ty đó]
    I -- nhiều --> L[Vào công ty dùng gần nhất,<br/>đổi qua ô chọn công ty ở header]
```

## W3. Super Admin đặt lại mật khẩu (quên mật khẩu)

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    actor AD as Super Admin
    participant API
    NV->>AD: Báo quên mật khẩu (ngoài hệ thống)
    AD->>API: POST /users/{id}/reset-password
    API->>API: Sinh mật khẩu tạm, hash Argon2id,<br/>must_change_password = true, thu hồi mọi phiên, audit
    API-->>AD: Mật khẩu tạm (hiển thị 1 lần)
    AD->>NV: Trao mật khẩu tạm
    NV->>API: POST /auth/login (mật khẩu tạm)
    API-->>NV: password_change_required
    NV->>API: POST /auth/change-password
    API-->>NV: Phiên đăng nhập mới
```

## W4. Nhân viên tạo hồ sơ danh thiếp (công khai ngay)

```mermaid
flowchart TD
    A[Nhân viên đăng nhập] --> B[Chọn công ty chưa có hồ sơ<br/>GET /me/profile-options]
    B --> C{Đã có hồ sơ ở công ty này?}
    C -- Có --> C1[Chuyển sang màn hình sửa hồ sơ]
    C -- Chưa --> D[Bước 1: Thông tin cá nhân<br/>điền sẵn họ tên, ảnh từ tài khoản]
    D --> E[Bước 2: Thông tin công ty<br/>công ty, phòng ban, chức danh, mã NV lấy từ membership - chỉ xem<br/>chọn thương hiệu]
    E --> F[Bước 3: Liên hệ<br/>theo cấu hình trường của công ty]
    F --> G[Bước 4: Chọn mẫu được phép,<br/>bật/tắt hiển thị từng trường, xem trước 2 mặt]
    G --> H[Bấm Hoàn tất]
    H --> I{Backend validate: trường bắt buộc,<br/>quyền sửa trường, mẫu được phép}
    I -- Lỗi --> F
    I -- Hợp lệ --> J[Transaction: tạo card_profiles + profile_versions v1<br/>+ qr_codes ACTIVE token ngẫu nhiên + audit]
    J --> K[Hiển thị QR và link /card/token<br/>đang công khai]
```

Dữ liệu các bước lưu tạm ở trình duyệt (localStorage) cho tới khi bấm Hoàn tất; không có trạng thái "nháp" trên server.

## W5. Chỉnh sửa hồ sơ (hiện ngay, vẫn lưu phiên bản)

```mermaid
flowchart TD
    A[Nhân viên hoặc Super Admin mở hồ sơ] --> B{Có quyền sửa?<br/>chủ hồ sơ + employee_can_edit + không LOCKED/ARCHIVED<br/>hoặc Super Admin}
    B -- Không --> X[Chỉ xem]
    B -- Có --> C[Sửa và bấm Lưu, gửi kèm lock_version]
    C --> D{lock_version khớp?}
    D -- Không --> E[409: có người vừa sửa,<br/>hiện bản mới nhất để sửa lại]
    D -- Có --> F[Tạo profile_versions vN+1 với data snapshot,<br/>current_version_id = vN+1, lock_version++, audit]
    F --> G[Trang công khai hiển thị nội dung mới ngay<br/>QR giữ nguyên]
```

Các trường hợp khác cũng tạo phiên bản mới theo cùng cơ chế: đổi mẫu (`TEMPLATE_CHANGE`), Super Admin đổi phòng ban/chức danh (`ORG_SYNC`), khôi phục bản cũ (`RESTORE`).

## W6. Vòng đời QR (độc lập với hồ sơ)

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Tạo hồ sơ
    [*] --> INACTIVE: Super Admin tạo hộ, chưa phát hành
    INACTIVE --> ACTIVE: Super Admin kích hoạt
    ACTIVE --> SUSPENDED: Super Admin tạm khóa
    SUSPENDED --> ACTIVE: Super Admin mở lại
    ACTIVE --> EXPIRED: Quá expires_at
    SUSPENDED --> EXPIRED: Quá expires_at
    EXPIRED --> ACTIVE: Super Admin gia hạn
    ACTIVE --> REVOKED: Super Admin thu hồi
    SUSPENDED --> REVOKED: Super Admin thu hồi
    EXPIRED --> REVOKED: Super Admin thu hồi
    REVOKED --> [*]
    note right of REVOKED
        Không mở lại được.
        Muốn dùng tiếp: cấp QR mới (token mới).
    end note
```

`INACTIVE` dùng khi Super Admin chủ động tắt QR trước khi phát hành (ví dụ hồ sơ tạo hộ, chưa muốn công khai) hoặc khi `is_public = false`.

## W7. Truy cập trang công khai qua QR

```mermaid
flowchart TD
    A[Quét QR mở /card/token] --> B[Rate limit theo IP]
    B --> C{Token tồn tại?}
    C -- Không --> N[Trang Hồ sơ không tồn tại]
    C -- Có --> D[Ghi qr_scans: thời điểm, IP, user agent]
    D --> E{QR status / expires_at}
    E -- SUSPENDED --> S[Trang QR tạm khóa]
    E -- REVOKED / EXPIRED --> R[Trang QR không còn hiệu lực]
    E -- INACTIVE --> S
    E -- ACTIVE --> F{Hồ sơ}
    F -- ARCHIVED / LOCKED / is_public = false --> S
    F -- public_mode = LEFT_COMPANY --> L[Trang Nhân viên không còn làm việc<br/>chỉ tên công ty + liên hệ chung]
    F -- bình thường --> G[Hiển thị trường visible_on_public_page<br/>gọi, email, Zalo, web, chỉ đường, lưu danh bạ .vcf]
```

## W8. Nhân viên nghỉ việc tại một công ty

```mermaid
flowchart TD
    A[Super Admin chọn nhân viên → Nghỉ việc] --> B[Nhập ngày nghỉ, lý do, chọn 1 hoặc nhiều phương án]
    B --> O1[1. Khóa QR ngay → REVOKED hoặc SUSPENDED]
    B --> O2[2. Giữ QR, public_mode = LEFT_COMPANY]
    B --> O3[3. Duy trì QR tới ngày hết hạn → đặt expires_at]
    B --> O4[4. Lưu trữ hồ sơ → ARCHIVED, ngừng công khai]
    B --> O5[5. Thu hồi quyền sửa → employee_can_edit = false]
    O1 & O2 & O3 & O4 & O5 --> C[membership công ty A: TERMINATED, end_date]
    C --> D[Ghi offboarding_actions + audit_logs: người làm, thời điểm, lý do]
    D --> E[Hồ sơ, QR, quyền ở công ty B không thay đổi]
```

Phương án 1 và 2, 1 và 3 loại trừ nhau; giao diện chặn chọn mâu thuẫn. Không xóa dữ liệu lịch sử.

## W9. In / xuất PDF hàng loạt (Đợt 6)

```mermaid
flowchart TD
    A[Super Admin lọc theo công ty, phòng ban, chức danh, chọn NV] --> B[Chọn mẫu + thông số in<br/>90×54 mm, 2 mặt, 300 DPI, bleed]
    B --> C[POST /exports/cards/check]
    C --> D[Danh sách đủ điều kiện / không đủ + lý do<br/>hồ sơ ARCHIVED/LOCKED, QR không ACTIVE, NV đã nghỉ]
    D --> E[Xác nhận xuất phần đủ điều kiện]
    E --> F[card_exports QUEUED, cố định profile_version_id từng dòng]
    F --> G[Worker render HTML → PDF bằng Chromium]
    G --> H[Từng dòng OK / FAILED, lô vẫn hoàn tất]
    H --> I[Tải PDF, lưu lịch sử xuất + audit]
```
