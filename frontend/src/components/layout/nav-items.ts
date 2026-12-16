import {
  Building2,
  ClipboardList,
  FileBarChart,
  IdCard,
  LayoutDashboard,
  LayoutTemplate,
  ListChecks,
  Network,
  Printer,
  QrCode,
  Settings,
  UserCog,
  Users,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  href: string;
  key: keyof (typeof import("../../../messages/vi.json"))["Nav"]; // khóa i18n trong namespace "Nav"
  icon: LucideIcon;
  phase: number; // đợt hiện thực màn hình
  adminOnly?: boolean; // chỉ Super Admin thấy
};

// Thứ tự theo cấu trúc thư mục trong architecture.md mục 7.
export const workNav: NavItem[] = [
  { href: "/dashboard", key: "dashboard", icon: LayoutDashboard, phase: 2 },
  { href: "/my-cards", key: "myCards", icon: IdCard, phase: 4 },
  { href: "/profiles", key: "profiles", icon: ClipboardList, phase: 4, adminOnly: true },
  { href: "/employees", key: "employees", icon: Users, phase: 3, adminOnly: true },
  { href: "/organization", key: "organization", icon: Network, phase: 3, adminOnly: true },
  { href: "/profile-fields", key: "profileFields", icon: ListChecks, phase: 4, adminOnly: true },
  { href: "/qr-management", key: "qr", icon: QrCode, phase: 5, adminOnly: true },
  { href: "/templates", key: "templates", icon: LayoutTemplate, phase: 6, adminOnly: true },
  { href: "/print", key: "print", icon: Printer, phase: 6, adminOnly: true },
  { href: "/reports", key: "reports", icon: FileBarChart, phase: 6, adminOnly: true }, // báo cáo tổng hợp dời sang Đợt 6
];

export const systemNav: NavItem[] = [
  { href: "/companies", key: "companies", icon: Building2, phase: 3, adminOnly: true },
  { href: "/users", key: "users", icon: UserCog, phase: 3, adminOnly: true },
  { href: "/audit-logs", key: "auditLogs", icon: ClipboardList, phase: 3, adminOnly: true },
  { href: "/settings", key: "settings", icon: Settings, phase: 5, adminOnly: true },
];

// Ô "Tài khoản của tôi" (mở từ thanh trên cùng, mọi người dùng).
export const accountNav: NavItem = { href: "/account", key: "account", icon: UserCog, phase: 3 };

export function findNavItem(path: string): NavItem | undefined {
  return [...workNav, ...systemNav, accountNav].find((item) => item.href === path);
}
