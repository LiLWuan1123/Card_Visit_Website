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
};

// Thứ tự theo cấu trúc thư mục trong architecture.md mục 7.
export const workNav: NavItem[] = [
  { href: "/dashboard", key: "dashboard", icon: LayoutDashboard, phase: 2 },
  { href: "/my-cards", key: "myCards", icon: IdCard, phase: 4 },
  { href: "/profiles", key: "profiles", icon: ClipboardList, phase: 4 },
  { href: "/employees", key: "employees", icon: Users, phase: 3 },
  { href: "/organization", key: "organization", icon: Network, phase: 3 },
  { href: "/profile-fields", key: "profileFields", icon: ListChecks, phase: 4 },
  { href: "/qr-management", key: "qr", icon: QrCode, phase: 5 },
  { href: "/templates", key: "templates", icon: LayoutTemplate, phase: 6 },
  { href: "/print", key: "print", icon: Printer, phase: 6 },
  { href: "/reports", key: "reports", icon: FileBarChart, phase: 5 },
];

export const systemNav: NavItem[] = [
  { href: "/companies", key: "companies", icon: Building2, phase: 3 },
  { href: "/users", key: "users", icon: UserCog, phase: 3 },
  { href: "/audit-logs", key: "auditLogs", icon: ClipboardList, phase: 3 },
  { href: "/settings", key: "settings", icon: Settings, phase: 3 },
];

export function findNavItem(path: string): NavItem | undefined {
  return [...workNav, ...systemNav].find((item) => item.href === path);
}
