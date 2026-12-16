"use client";

import { useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { systemNav, workNav, type NavItem } from "./nav-items";

function NavGroup({ title, items, onNavigate }: { title: string; items: NavItem[]; onNavigate?: () => void }) {
  const t = useTranslations("Nav");
  const pathname = usePathname();
  if (items.length === 0) return null;
  return (
    <div className="space-y-1">
      <p className="px-3 pb-1 text-xs font-semibold uppercase tracking-wider text-navy-100/60">{title}</p>
      {items.map(({ href, key, icon: Icon }) => {
        const active = pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
              active ? "bg-navy-700 font-medium text-gold-300" : "text-navy-100 hover:bg-navy-700/60 hover:text-white"
            }`}
          >
            <Icon className="size-4 shrink-0" aria-hidden />
            {t(key)}
          </Link>
        );
      })}
    </div>
  );
}

export function Sidebar({ open = false, onClose }: { open?: boolean; onClose?: () => void }) {
  const t = useTranslations();
  const { isSuperAdmin } = useAuth();
  const visible = (items: NavItem[]) => items.filter((i) => isSuperAdmin || !i.adminOnly);
  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-navy-900/50 md:hidden" onClick={onClose} aria-hidden />}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 shrink-0 flex-col bg-navy-900 md:static md:flex ${open ? "flex" : "hidden"}`}
      >
        <div className="flex h-16 items-center gap-2 border-b border-navy-700 px-5">
          <span className="inline-flex size-8 items-center justify-center rounded bg-gold-500 text-sm font-bold text-navy-900">
            DC
          </span>
          <span className="font-semibold text-white">{t("App.name")}</span>
        </div>
        <nav className="flex-1 space-y-6 overflow-y-auto p-3">
          <NavGroup title={t("Nav.groupWork")} items={visible(workNav)} onNavigate={onClose} />
          {/* Nhóm Hệ thống chỉ hiện với Super Admin (backend vẫn kiểm tra quyền ở mọi API). */}
          <NavGroup title={t("Nav.groupSystem")} items={visible(systemNav)} onNavigate={onClose} />
        </nav>
      </aside>
    </>
  );
}
