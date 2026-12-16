"use client";

import { useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";
import { systemNav, workNav, type NavItem } from "./nav-items";

function NavGroup({ title, items }: { title: string; items: NavItem[] }) {
  const t = useTranslations("Nav");
  const pathname = usePathname();
  return (
    <div className="space-y-1">
      <p className="px-3 pb-1 text-xs font-semibold uppercase tracking-wider text-navy-100/60">
        {title}
      </p>
      {items.map(({ href, key, icon: Icon }) => {
        const active = pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
              active
                ? "bg-navy-700 font-medium text-gold-300"
                : "text-navy-100 hover:bg-navy-700/60 hover:text-white"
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

export function Sidebar() {
  const t = useTranslations();
  return (
    <aside className="hidden w-64 shrink-0 flex-col bg-navy-900 md:flex">
      <div className="flex h-16 items-center gap-2 border-b border-navy-700 px-5">
        <span className="inline-flex size-8 items-center justify-center rounded bg-gold-500 text-sm font-bold text-navy-900">
          DC
        </span>
        <span className="font-semibold text-white">{t("App.name")}</span>
      </div>
      <nav className="flex-1 space-y-6 overflow-y-auto p-3">
        <NavGroup title={t("Nav.groupWork")} items={workNav} />
        {/* Đợt 3: nhóm Hệ thống chỉ hiện với Super Admin */}
        <NavGroup title={t("Nav.groupSystem")} items={systemNav} />
      </nav>
    </aside>
  );
}
