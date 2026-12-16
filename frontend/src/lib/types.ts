// Kiểu dữ liệu trả về từ API (khớp schema Pydantic ở backend).

export type Page<T> = { items: T[]; page: number; page_size: number; total: number };

export type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
  password_change_required: boolean;
};

export type MeCompany = {
  id: string;
  code: string;
  name: string;
  display_name: string | null;
  logo_path: string | null;
  status: string;
  membership_id: string;
  role_code: string;
  employment_status: string;
  permissions: string[];
};

export type Me = {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  avatar_path: string | null;
  is_super_admin: boolean;
  preferred_locale: "vi" | "en";
  must_change_password: boolean;
  permissions: string[];
  companies: MeCompany[];
};

export type Status = "ACTIVE" | "INACTIVE";
export type UserStatus = "ACTIVE" | "LOCKED" | "DISABLED";
export type EmploymentStatus = "ACTIVE" | "ON_LEAVE" | "TERMINATED";

export type Company = {
  id: string;
  code: string;
  name: string;
  display_name: string | null;
  logo_path: string | null;
  website: string | null;
  email: string | null;
  phone: string | null;
  address: string | null;
  tax_code: string | null;
  brand_settings: Record<string, unknown>;
  status: Status;
  created_at: string;
  updated_at: string;
  member_count?: number;
};

export type OrgItem = {
  id: string;
  company_id: string;
  code: string;
  name: string;
  status: Status;
  created_at: string;
  updated_at: string;
  logo_path?: string | null; // thương hiệu
  parent_id?: string | null; // phòng ban
  name_en?: string | null; // chức danh
};

export type Member = {
  id: string;
  company_id: string;
  user_id: string;
  email: string;
  full_name: string;
  phone: string | null;
  user_status: UserStatus;
  role_id: string;
  role_code: string;
  department_id: string | null;
  department_name: string | null;
  position_id: string | null;
  position_name: string | null;
  employee_code: string | null;
  start_date: string | null;
  end_date: string | null;
  employment_status: EmploymentStatus;
  has_profile: boolean;
  created_at: string;
};

export type User = {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  avatar_path: string | null;
  is_super_admin: boolean;
  status: UserStatus;
  must_change_password: boolean;
  preferred_locale: "vi" | "en";
  locked_until: string | null;
  last_login_at: string | null;
  created_at: string;
};

export type UserMembership = {
  membership_id: string;
  company_id: string;
  company_code: string;
  company_name: string;
  role_code: string;
  employment_status: EmploymentStatus;
  department_name: string | null;
  position_name: string | null;
  employee_code: string | null;
  start_date: string | null;
  end_date: string | null;
};

export type UserDetail = User & { memberships: UserMembership[] };

export type LoginHistory = {
  id: number;
  email_attempted: string;
  success: boolean;
  failure_reason: string | null;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
};

export type AuditLog = {
  id: string;
  created_at: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  actor_id: string | null;
  actor_name: string | null;
  actor_email: string | null;
  company_id: string | null;
  company_name: string | null;
  old_data: Record<string, unknown> | null;
  new_data: Record<string, unknown> | null;
  ip_address: string | null;
  request_id: string | null;
};

export type DashboardData = {
  is_super_admin: boolean;
  companies_total: number | null;
  companies_active: number | null;
  users_total: number | null;
  users_locked: number | null;
  my_companies: number;
  my_profiles: number;
  company: { id: string; name: string; members_active: number; profiles: number } | null;
};

// ---------------------------------------------------------------- Đợt 4: hồ sơ

export type FieldGroupCode = "PERSONAL" | "BUSINESS" | "CONTACT" | "EXTRA";
export type FieldType = "TEXT" | "TEXTAREA" | "EMAIL" | "PHONE" | "URL" | "IMAGE" | "SELECT" | "MULTI_TEXT" | "LINKS";

export type FieldDefinition = {
  id: string;
  field_key: string;
  group_code: FieldGroupCode;
  field_type: FieldType;
  source: "PROFILE" | "MEMBERSHIP" | "COMPANY";
  label_i18n: { vi?: string; en?: string };
  validation_rules: { max_length?: number; max_items?: number; options?: string[] };
  is_system: boolean;
  sort_order: number;
};

export type EffectiveField = Omit<FieldDefinition, "sort_order"> & {
  is_input: boolean;
  is_enabled: boolean;
  is_required: boolean;
  visible_on_card: boolean;
  visible_on_public_page: boolean;
  employee_can_edit: boolean;
  display_order: number;
  default_value: unknown;
};

export type ProfileFieldsConfig = {
  company_id: string;
  company_name: string;
  fields: EffectiveField[];
  brands: { id: string; name: string }[];
};

export type LinkItem = { label: string; url: string };
export type FieldValue = string | string[] | LinkItem[] | null;
export type Visibility = Record<string, { card: boolean; public: boolean }>;

export type ProfileData = {
  personal: Record<string, FieldValue>;
  business: Record<string, string | null>;
  contact: Record<string, FieldValue>;
  extra: Record<string, FieldValue>;
  visibility: Visibility;
};

export type ProfileStatus = "ACTIVE" | "LOCKED" | "ARCHIVED";
export type VersionSource = "CREATE" | "EDIT" | "ADMIN_EDIT" | "ORG_SYNC" | "RESTORE" | "TEMPLATE_CHANGE";

export type QrBrief = { id: string; token: string; status: string; expires_at: string | null };

export type VersionSummary = {
  id: string;
  version_number: number;
  source: VersionSource;
  change_note: string | null;
  created_at: string;
  created_by: string | null;
  created_by_name: string | null;
  restored_from_id: string | null;
  restored_from_number: number | null;
  is_current: boolean;
};

export type VersionDetail = VersionSummary & { data: ProfileData; template_version_id: string | null };

export type ProfileSummary = {
  id: string;
  company_id: string;
  company_name: string;
  user_id: string;
  user_email: string;
  full_name: string | null;
  department_name: string | null;
  position_name: string | null;
  employee_code: string | null;
  employment_status: EmploymentStatus;
  status: ProfileStatus;
  is_public: boolean;
  employee_can_edit: boolean;
  public_mode: "NORMAL" | "LEFT_COMPANY";
  version_number: number | null;
  updated_at: string;
  qr: QrBrief | null;
};

export type ProfileDetail = ProfileSummary & {
  membership_id: string;
  brand_id: string | null;
  lock_version: number;
  created_at: string;
  can_edit: boolean;
  can_change_template: boolean;
  can_download_pdf: boolean;
  template: ProfileTemplateInfo | null;
  current_version: VersionDetail | null;
};

export type ProfileTemplateInfo = {
  template_id: string;
  template_name: string;
  template_status: TemplateStatus;
  version_id: string;
  version_number: number;
  is_default: boolean; // hồ sơ chưa chọn mẫu ⇒ theo mẫu mặc định công ty
  latest_version_id: string | null; // mẫu đã có version mới hơn
  latest_version_number: number | null;
};

export type ProfileOption = {
  company_id: string;
  company_name: string;
  membership_id: string;
  prefill: { personal?: Record<string, FieldValue> };
};

export type FieldChange = { group: string; field_key: string; old: unknown; new: unknown };
export type VersionCompare = { from_version: VersionSummary; to_version: VersionSummary; changes: FieldChange[] };

// ---------------------------------------------------------------- Đợt 5: QR, trang công khai

export type QrStatus = "INACTIVE" | "ACTIVE" | "SUSPENDED" | "EXPIRED" | "REVOKED";

export type QrInfo = {
  id: string;
  token: string;
  status: QrStatus; // đã tính expires_at
  stored_status: QrStatus;
  public_url: string;
  activated_at: string | null;
  expires_at: string | null;
  suspended_at: string | null;
  revoked_at: string | null;
  status_reason: string | null;
  created_at: string;
};

export type ProfileQr = { profile_id: string; current: QrInfo | null; history: QrInfo[]; can_manage: boolean };

export type QrListItem = QrInfo & {
  profile_id: string;
  company_id: string;
  full_name: string | null;
  user_email: string;
  employee_code: string | null;
  department_name: string | null;
  employment_status: EmploymentStatus;
  profile_status: ProfileStatus;
  public_mode: "NORMAL" | "LEFT_COMPANY";
  scan_count: number;
  last_scanned_at: string | null;
};

export type ScanOutcome = "SHOWN" | "BLOCKED" | "LEFT_NOTICE";

export type ScanStats = {
  total: number;
  last_30_days: number;
  unique_ips_30_days: number;
  by_outcome: Partial<Record<ScanOutcome, number>>;
  by_day: { date: string; count: number }[];
  ip_retention_months: number;
  items: {
    id: number;
    scanned_at: string;
    ip_address: string | null;
    user_agent: string | null;
    referer: string | null;
    outcome: ScanOutcome;
    token_tail: string;
  }[];
  page: number;
  page_size: number;
  items_total: number;
};

export type OffboardAction = "QR_REVOKE" | "QR_SUSPEND" | "SHOW_LEFT_NOTICE" | "QR_EXPIRE_ON" | "ARCHIVE_PROFILE" | "REVOKE_EDIT";

export type OffboardingRecord = {
  id: string;
  action: OffboardAction;
  reason: string | null;
  effective_date: string;
  actor_id: string;
  actor_name: string | null;
  profile_id: string | null;
  created_at: string;
};

export type SystemSettings = {
  public_base_url: string;
  qr_scan_ip_retention_months: number;
  max_upload_mb: number;
  left_company_message: string | null;
  support_contact: string | null;
};

export type PublicState = "ACTIVE" | "INACTIVE" | "SUSPENDED" | "REVOKED" | "EXPIRED" | "LEFT_COMPANY" | "UNAVAILABLE" | "NOT_FOUND";

export type PublicField = {
  key: string;
  group: "personal" | "business" | "contact" | "extra";
  type: FieldType;
  label: { vi?: string; en?: string };
  value: string | string[] | LinkItem[];
};

export type PublicCardResponse = {
  state: PublicState;
  card: {
    full_name: string;
    display_name: string | null;
    avatar_url: string | null;
    position_name: string | null;
    department_name: string | null;
    company: { name: string; logo_url: string | null; website: string | null };
    fields: PublicField[];
    vcard_available: boolean;
  } | null;
  notice: {
    full_name: string | null;
    company_name: string | null;
    company_logo_url: string | null;
    company_website: string | null;
    message: string | null;
  } | null;
  support_contact: string | null;
};

// ---------------------------------------------------------------- Đợt 6: mẫu, in ấn, báo cáo

export type TemplateStatus = "DRAFT" | "ACTIVE" | "RETIRED";
export type TemplateScope = "SYSTEM" | "COMPANY";
export type FrontLayout = "classic" | "centered" | "band" | "split";
export type BackLayout = "qr_right" | "qr_center" | "logo_center";

export type SideConfig = {
  background: string;
  text_color: string;
  accent_color: string;
  muted_color: string;
  font_family: "sans" | "serif";
  show_logo: boolean;
  show_avatar: boolean;
  border: boolean;
  fields: string[];
};

export type TemplateConfig = {
  front: SideConfig & { layout: FrontLayout };
  back: SideConfig & { layout: BackLayout };
  qr: { side: "front" | "back"; size_mm: number; dark_color: string; light_color: string; caption: string | null };
};

export type TemplateVersionBrief = { id: string; version_number: number; published_at: string | null };

export type TemplateVersion = TemplateVersionBrief & {
  template_id: string;
  config: TemplateConfig;
  change_note: string | null;
  created_at: string;
  created_by_name: string | null;
  is_current: boolean;
  profile_count: number;
};

export type CardTemplate = {
  id: string;
  scope: TemplateScope;
  company_id: string | null;
  company_name: string | null;
  code: string;
  name: string;
  description: string | null;
  status: TemplateStatus;
  available_to_all: boolean;
  sort_order: number;
  current_version: TemplateVersionBrief | null;
  draft_version: TemplateVersionBrief | null;
  granted_company_ids: string[];
  profile_count: number;
  created_at: string;
  updated_at: string;
};

export type CardTemplateDetail = CardTemplate & { versions: TemplateVersion[] };

export type AvailableTemplate = {
  template_id: string;
  code: string;
  name: string;
  description: string | null;
  scope: TemplateScope;
  version_id: string;
  version_number: number;
  is_default: boolean;
};

export type PreviewItem = { template_version_id: string | null; front_html: string; back_html: string; warnings: string[] };
export type PreviewResponse = { items: PreviewItem[] };

export type ExportReason =
  | "NO_PROFILE"
  | "EMPLOYEE_TERMINATED"
  | "COMPANY_INACTIVE"
  | "PROFILE_ARCHIVED"
  | "PROFILE_LOCKED"
  | "LEFT_COMPANY"
  | "PROFILE_NOT_PUBLIC"
  | "NO_VERSION"
  | "QR_MISSING"
  | "QR_NOT_ACTIVE"
  | "TEMPLATE_UNAVAILABLE";

export type ExportCheckItem = {
  membership_id: string;
  profile_id: string | null;
  user_id: string;
  full_name: string;
  email: string;
  employee_code: string | null;
  department_name: string | null;
  position_name: string | null;
  profile_status: ProfileStatus | null;
  qr_status: QrStatus | null;
  template_version_id: string | null;
  template_name: string | null;
  eligible: boolean;
  reasons: ExportReason[];
};

export type ExportCheckResult = { items: ExportCheckItem[]; eligible_count: number; ineligible_count: number };

export type ExportStatus = "QUEUED" | "RUNNING" | "DONE" | "FAILED";

export type CardExport = {
  id: string;
  company_id: string;
  company_name: string;
  export_type: "SINGLE" | "BATCH";
  status: ExportStatus;
  total_records: number;
  success_records: number;
  failed_records: number;
  skipped_records: number;
  template_name: string | null;
  print_settings: { bleed_mm?: number; crop_marks?: boolean };
  filters: Record<string, unknown>;
  created_by: string;
  created_by_name: string | null;
  created_at: string;
  finished_at: string | null;
  error_message: string | null;
  file_available: boolean;
};

export type CardExportItem = {
  id: string;
  profile_id: string;
  full_name: string | null;
  version_number: number | null;
  template_name: string | null;
  status: "OK" | "SKIPPED" | "FAILED" | null;
  error_code: string | null;
};

export type CardExportDetail = CardExport & { items: CardExportItem[] };

export type ReportOverview = {
  company_id: string | null;
  days: number;
  start_date: string;
  end_date: string;
  profiles_total: number;
  profiles_by_status: Record<string, number>;
  qr_by_status: Record<string, number>;
  scans_total: number;
  scans_unique_ips: number;
  scans_by_outcome: Record<string, number>;
  scans_by_day: { date: string; shown: number; blocked: number; left_notice: number }[];
  top_profiles: { profile_id: string; full_name: string; company_name: string; scans: number }[];
  template_usage: { template_id: string | null; name: string; profiles: number }[];
  exports: { exports: number; cards_printed: number; failed: number };
  companies: {
    company_id: string;
    name: string;
    status: string;
    members_active: number;
    profiles: number;
    qr_active: number;
    scans: number;
    cards_printed: number;
  }[];
};
