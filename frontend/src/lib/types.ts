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
  current_version: VersionDetail | null;
};

export type ProfileOption = {
  company_id: string;
  company_name: string;
  membership_id: string;
  prefill: { personal?: Record<string, FieldValue> };
};

export type FieldChange = { group: string; field_key: string; old: unknown; new: unknown };
export type VersionCompare = { from_version: VersionSummary; to_version: VersionSummary; changes: FieldChange[] };
