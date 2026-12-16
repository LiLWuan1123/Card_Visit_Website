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
