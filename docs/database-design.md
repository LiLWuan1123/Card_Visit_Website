# Thiết kế cơ sở dữ liệu – Digital Business Card

> Đợt 1 – Phiên bản 1.0 – 16/12/2026. PostgreSQL 16. Đây là mô hình để tạo migration ở Đợt 2–6; các thay đổi so với đặc tả gốc được nêu ở mục 4.

## 1. Quy ước chung

- Khóa chính `UUID` (sinh bằng `uuid7` ở ứng dụng để chèn tuần tự, tránh phân mảnh index). Riêng bảng log khối lượng lớn (`qr_scans`, `login_history`) dùng `BIGINT IDENTITY` vì không bao giờ lộ ra ngoài.
- Mọi bảng nghiệp vụ có `created_at`, `updated_at` (`timestamptz`, UTC). Hiển thị theo giờ Việt Nam ở frontend.
- Bảng thuộc phạm vi công ty có `company_id NOT NULL` + index.
- Không xóa cứng dữ liệu có phát sinh nghiệp vụ: dùng `status` (ARCHIVED/INACTIVE) hoặc `deleted_at`. Bảng phiên bản và log là **chỉ thêm** (append-only).
- Email lưu kiểu `citext` để unique không phân biệt hoa thường.
- Enum dùng `VARCHAR + CHECK` (dễ migrate hơn enum Postgres).
- JSONB chỉ dùng cho: nội dung phiên bản hồ sơ (snapshot), cấu hình mẫu, cấu hình thương hiệu, rule validate. Dữ liệu quan hệ (công ty, phòng ban, chức danh, vai trò) luôn chuẩn hóa.

## 2. Sơ đồ ERD

### 2.1. Tài khoản, tổ chức, phân quyền

```mermaid
erDiagram
    users ||--o{ memberships : "thuộc"
    users ||--o{ user_sessions : "có"
    users ||--o{ login_history : "ghi"
    companies ||--o{ memberships : "có"
    companies ||--o{ brands : "có"
    companies ||--o{ departments : "có"
    companies ||--o{ positions : "có"
    departments ||--o{ departments : "cha-con"
    departments |o--o{ memberships : "gán"
    positions |o--o{ memberships : "gán"
    roles ||--o{ memberships : "vai trò"
    roles ||--o{ role_permissions : ""
    permissions ||--o{ role_permissions : ""

    users {
        uuid id PK
        citext email UK
        string password_hash
        string full_name
        string phone
        string avatar_path
        bool is_super_admin
        string status "ACTIVE|LOCKED|DISABLED"
        bool must_change_password
        int token_version
        string preferred_locale "vi|en"
        int failed_login_count
        timestamptz locked_until
        timestamptz last_login_at
    }
    companies {
        uuid id PK
        string code UK
        string name
        string display_name
        string logo_path
        string website
        string email
        string phone
        string address
        string tax_code
        jsonb brand_settings
        uuid default_template_version_id FK
        string status "ACTIVE|INACTIVE"
    }
    brands {
        uuid id PK
        uuid company_id FK
        string code
        string name
        string logo_path
        string status
    }
    departments {
        uuid id PK
        uuid company_id FK
        uuid parent_id FK
        string code
        string name
        string status
    }
    positions {
        uuid id PK
        uuid company_id FK
        string code
        string name
        string name_en
        string status
    }
    memberships {
        uuid id PK
        uuid user_id FK
        uuid company_id FK
        uuid role_id FK
        uuid department_id FK
        uuid position_id FK
        string employee_code
        date start_date
        date end_date
        string employment_status "ACTIVE|ON_LEAVE|TERMINATED"
    }
    roles {
        uuid id PK
        string code UK "EMPLOYEE (mở rộng sau)"
        string name
        bool is_system
    }
    permissions {
        uuid id PK
        string code UK
        string name
    }
    role_permissions {
        uuid role_id PK,FK
        uuid permission_id PK,FK
    }
    user_sessions {
        uuid id PK
        uuid user_id FK
        string refresh_token_hash UK
        timestamptz expires_at
        timestamptz revoked_at
        inet ip_address
        string user_agent
    }
    login_history {
        bigint id PK
        uuid user_id FK
        citext email_attempted
        bool success
        string failure_reason
        inet ip_address
        string user_agent
        timestamptz created_at
    }
```

### 2.2. Hồ sơ, trường động, QR, mẫu, in ấn, log

```mermaid
erDiagram
    memberships ||--o| card_profiles : "tối đa 1"
    card_profiles ||--o{ profile_versions : "lịch sử"
    card_profiles ||--o{ qr_codes : "1 QR hiệu lực"
    qr_codes ||--o{ qr_scans : "lượt quét"
    field_definitions ||--o{ company_field_settings : "cấu hình"
    companies ||--o{ company_field_settings : ""
    card_templates ||--o{ card_template_versions : ""
    card_templates ||--o{ company_template_grants : "cấp quyền"
    card_template_versions ||--o{ profile_versions : "dùng mẫu"
    card_exports ||--o{ card_export_items : ""
    card_profiles ||--o{ card_export_items : ""
    card_profiles ||--o{ offboarding_actions : ""

    card_profiles {
        uuid id PK
        uuid membership_id FK,UK
        uuid user_id FK
        uuid company_id FK
        uuid brand_id FK
        uuid current_version_id FK
        string status "ACTIVE|LOCKED|ARCHIVED"
        bool is_public
        bool employee_can_edit
        string public_mode "NORMAL|LEFT_COMPANY"
        int lock_version
    }
    profile_versions {
        uuid id PK
        uuid profile_id FK
        int version_number
        jsonb data
        uuid template_version_id FK
        string source "CREATE|EDIT|ADMIN_EDIT|ORG_SYNC|RESTORE|TEMPLATE_CHANGE"
        uuid restored_from_id FK
        string change_note
        uuid created_by FK
        timestamptz created_at
    }
    field_definitions {
        uuid id PK
        string field_key UK
        string group_code "PERSONAL|BUSINESS|CONTACT|EXTRA"
        string field_type
        string source "PROFILE|MEMBERSHIP|COMPANY"
        jsonb label_i18n
        jsonb validation_rules
        bool is_system
    }
    company_field_settings {
        uuid company_id PK,FK
        uuid field_id PK,FK
        bool is_enabled
        bool is_required
        bool visible_on_card
        bool visible_on_public_page
        bool employee_can_edit
        int display_order
        jsonb default_value
    }
    qr_codes {
        uuid id PK
        uuid profile_id FK
        string token UK
        string status "INACTIVE|ACTIVE|SUSPENDED|EXPIRED|REVOKED"
        timestamptz activated_at
        timestamptz expires_at
        timestamptz suspended_at
        timestamptz revoked_at
        string status_reason
    }
    qr_scans {
        bigint id PK
        uuid qr_code_id FK
        uuid company_id
        timestamptz scanned_at
        inet ip_address
        string user_agent
        string referer
        string outcome "SHOWN|BLOCKED|LEFT_NOTICE"
    }
    card_templates {
        uuid id PK
        uuid company_id FK "null = mẫu chung"
        string scope "SYSTEM|COMPANY"
        string code
        string name
        uuid current_version_id FK
        string status "DRAFT|ACTIVE|RETIRED"
    }
    card_template_versions {
        uuid id PK
        uuid template_id FK
        int version_number
        jsonb front_config
        jsonb back_config
        jsonb qr_config
        string preview_image_path
        timestamptz published_at
    }
    company_template_grants {
        uuid company_id PK,FK
        uuid template_id PK,FK
    }
    card_exports {
        uuid id PK
        uuid company_id FK
        string export_type "SINGLE|BATCH"
        jsonb filters
        jsonb print_settings
        string status "QUEUED|RUNNING|DONE|FAILED"
        int total_records
        int success_records
        int failed_records
        string file_path
        uuid created_by FK
    }
    card_export_items {
        uuid id PK
        uuid export_id FK
        uuid profile_id FK
        uuid profile_version_id FK
        string status "OK|SKIPPED|FAILED"
        string error_code
    }
    offboarding_actions {
        uuid id PK
        uuid membership_id FK
        uuid profile_id FK
        string action
        string reason
        date effective_date
        uuid actor_id FK
    }
    audit_logs {
        uuid id PK
        uuid actor_id FK
        uuid company_id FK
        string action
        string entity_type
        uuid entity_id
        jsonb old_data
        jsonb new_data
        inet ip_address
        string user_agent
        string request_id
    }
```

## 3. Ràng buộc và index quan trọng

| Bảng | Ràng buộc / index | Mục đích |
|------|-------------------|----------|
| `users` | `UNIQUE(email)` (citext) | Một người một tài khoản |
| `memberships` | `UNIQUE(user_id, company_id)` | Một người chỉ có một quan hệ với mỗi công ty |
| `memberships` | `UNIQUE(company_id, employee_code) WHERE employee_code IS NOT NULL` | Mã NV không trùng trong công ty |
| `card_profiles` | `UNIQUE(membership_id)` | **Tối đa 1 hồ sơ mỗi người mỗi công ty** (quyết định #1) |
| `card_profiles` | `CHECK` + trigger: `(user_id, company_id)` khớp với membership | Tránh lệch dữ liệu khi denormalize |
| `profile_versions` | `UNIQUE(profile_id, version_number)` | Chống ghi đè đồng thời |
| `qr_codes` | `UNIQUE(token)` | Token công khai duy nhất |
| `qr_codes` | `UNIQUE(profile_id) WHERE status IN ('INACTIVE','ACTIVE','SUSPENDED')` | Mỗi hồ sơ chỉ 1 QR còn hiệu lực (giả định 11.2-2) |
| `qr_scans` | `INDEX(qr_code_id, scanned_at DESC)`, `INDEX(company_id, scanned_at)` | Báo cáo; có thể partition theo tháng khi lớn |
| `card_templates` | `UNIQUE(company_id, code)` NULLS NOT DISTINCT | Mã mẫu không trùng trong phạm vi |
| `card_template_versions` | `UNIQUE(template_id, version_number)`; bất biến sau `published_at` | Sửa mẫu đã dùng không ảnh hưởng bản đã phát hành |
| `departments`, `positions`, `brands` | `UNIQUE(company_id, code)` | |
| Mọi FK tới bảng có `company_id` | FK kép `(company_id, id)` cho `memberships.department_id/position_id`, `card_profiles.brand_id` | **Chặn ở tầng DB** việc gán phòng ban/chức danh/thương hiệu của công ty B cho quan hệ ở công ty A |
| `audit_logs` | `INDEX(company_id, created_at)`, `INDEX(entity_type, entity_id)` | Tra cứu lịch sử |

Ghi chú FK kép: `departments`, `positions`, `brands` có thêm `UNIQUE(company_id, id)`; `memberships` tham chiếu `FOREIGN KEY (company_id, department_id) REFERENCES departments(company_id, id)`.

## 4. Thay đổi so với mô hình trong đặc tả (Phần IV)

| # | Đặc tả gốc | Đề xuất | Lý do |
|---|-----------|---------|-------|
| 1 | `employee_company_relations` + `user_company_roles` tách riêng | Gộp thành **`memberships`** có `role_id` (mặc định `EMPLOYEE`) | Chỉ còn 2 vai trò: Super Admin (toàn hệ thống) và Nhân viên. Một bảng tránh lệch dữ liệu giữa 2 bảng; giữ `role_id` để thêm vai trò sau không phải đổi schema |
| 2 | Super Admin là một role trong `user_company_roles` | Cờ `users.is_super_admin` | Super Admin không gắn công ty; tránh bản ghi `company_id = NULL` trong bảng phạm vi công ty |
| 3 | `employee_profiles` có `user_id + company_id` | `card_profiles.membership_id` UNIQUE (giữ thêm `user_id`, `company_id` để lọc nhanh) | Ép quy tắc 1 hồ sơ/công ty và gắn hồ sơ với đúng quan hệ công tác |
| 4 | `profile_versions.status`, `submitted_at`, `approved_at`, `approved_by` | **Bỏ**. Phiên bản là bản ghi bất biến; `card_profiles.current_version_id` trỏ phiên bản đang hiển thị | Không còn phê duyệt (quyết định #2–4) |
| 5 | `profile_versions.profile_data` **và** `profile_field_values` | Chỉ giữ **`profile_versions.data` (JSONB snapshot)** | Đặc tả lưu cùng dữ liệu 2 nơi. Snapshot JSONB bất biến giúp xem/khôi phục phiên bản dễ; lọc in ấn theo phòng ban/chức danh dùng `memberships` (đã chuẩn hóa) |
| 6 | `profile_fields` có `company_id` nullable + `requires_approval` | `field_definitions` (định nghĩa toàn hệ thống) + `company_field_settings` (cấu hình mỗi công ty); bỏ `requires_approval` | Công ty bật/tắt và cấu hình trường mà không nhân bản định nghĩa; trường riêng công ty vẫn thêm được (`field_definitions.company_id` có thể bổ sung sau) |
| 7 | `profile_template_assignments` | `profile_versions.template_version_id` | Đổi mẫu = tạo phiên bản mới (source `TEMPLATE_CHANGE`) ⇒ lịch sử đổi mẫu có sẵn, không cần bảng riêng |
| 8 | `approval_logs` | **Bỏ** | Không còn phê duyệt |
| 9 | `profile_change_logs` | **Bỏ**, dùng `profile_versions` (có `created_by`, `source`) + `audit_logs` | Thông tin trùng lặp |
| 10 | – | Thêm `qr_scans` | Lưu lượt quét + IP (quyết định #8) |
| 11 | – | Thêm `user_sessions`, `login_history`, `users.must_change_password`, `users.token_version` | Thu hồi phiên, lịch sử đăng nhập, bắt đổi mật khẩu sau khi Super Admin reset (quyết định #9) |
| 12 | – | Thêm `offboarding_actions`, `card_profiles.public_mode` | Xử lý nghỉ việc có nhật ký, lý do, theo từng công ty |
| 13 | – | Thêm `company_template_grants`, `companies.default_template_version_id` | Cấp quyền dùng mẫu chung, mẫu mặc định |
| 14 | – | `users.preferred_locale`, `positions.name_en`, `field_definitions.label_i18n` | Song ngữ giao diện (quyết định #11) |

## 5. Nội dung `profile_versions.data`

Snapshot đầy đủ những gì hiển thị trên danh thiếp tại thời điểm tạo phiên bản, gồm cả trường lấy từ tổ chức để bản cũ in lại vẫn đúng:

```json
{
  "personal": { "avatar_path": "...", "full_name": "Nguyễn Văn A", "display_name": "Anh Nguyễn" },
  "business": { "company_name": "Công ty A", "brand_name": "Brand X",
                "department_name": "Kinh doanh", "position_name": "Trưởng phòng Kinh doanh",
                "employee_code": "A-0012", "office_address": "..." },
  "contact":  { "phone": "...", "work_email": "...", "website": "...", "zalo": "...",
                "linkedin": "...", "facebook": "...", "whatsapp": "...", "google_maps": "..." },
  "extra":    { "bio": "...", "expertise": ["..."], "services": ["..."], "links": [{"label": "...", "url": "..."}] },
  "visibility": { "phone": { "card": true, "public": true }, "zalo": { "card": false, "public": true } }
}
```

- Nhóm `business` lấy từ `memberships`/`companies` (nguồn `MEMBERSHIP`/`COMPANY`), nhân viên **không sửa** được. Khi Super Admin đổi phòng ban/chức danh của membership, hệ thống tự tạo phiên bản mới (source `ORG_SYNC`) ⇒ danh thiếp cập nhật ngay và vẫn có lịch sử.
- Không bao giờ sao chép thông tin công ty A sang hồ sơ công ty B: hồ sơ mới ở công ty B chỉ được điền sẵn nhóm `personal` (họ tên, ảnh) từ `users`.

## 6. Các điểm có nguy cơ xung đột dữ liệu và cách xử lý

| # | Tình huống | Xử lý |
|---|-----------|-------|
| X1 | Hai người (nhân viên và Super Admin) cùng sửa một hồ sơ | Khóa lạc quan: client gửi `lock_version`; lệch ⇒ 409 `PROFILE_VERSION_CONFLICT`, frontend cho xem thay đổi mới rồi sửa lại. Ghi phiên bản trong transaction `SELECT ... FOR UPDATE` trên `card_profiles` |
| X2 | Tạo trùng hồ sơ cùng công ty (bấm 2 lần) | `UNIQUE(membership_id)` ⇒ 409 `PROFILE_ALREADY_EXISTS` |
| X3 | Gán phòng ban/chức danh của công ty khác | FK kép `(company_id, id)` |
| X4 | Cấp QR thứ 2 khi QR cũ còn hiệu lực | Partial unique index trên `qr_codes` |
| X5 | Sửa mẫu đang được dùng | Version mẫu bất biến; hồ sơ giữ `template_version_id` cũ cho tới khi chủ động chuyển |
| X6 | Nhân viên nghỉ ở công ty A | Chỉ tác động `memberships`/`card_profiles` của công ty A; test bắt buộc nhóm F/J |
| X7 | Nhân viên quay lại làm ở công ty cũ | Kích hoạt lại membership và hồ sơ cũ (giữ nguyên QR nếu chưa thu hồi) – không tạo hồ sơ thứ 2 |
| X8 | Đổi email/đặt lại mật khẩu của người thuộc nhiều công ty | Đã chốt: chỉ Super Admin thực hiện, nên không có công ty nào tác động lên tài khoản dùng chung |
| X9 | Tạo tài khoản bằng email đã tồn tại | Không tạo mới: Super Admin **liên kết** tài khoản sẵn có vào công ty |
| X10 | QR hết hạn nhưng job chưa chạy | Trang công khai kiểm tra `expires_at < now()` trực tiếp, không chỉ dựa vào `status` |
| X11 | Super Admin tự gỡ quyền của mình | Chặn: hệ thống luôn còn ≥ 1 Super Admin đang hoạt động |
| X12 | Xuất PDF trong lúc hồ sơ đang sửa | `card_export_items.profile_version_id` cố định phiên bản tại thời điểm xếp hàng |
