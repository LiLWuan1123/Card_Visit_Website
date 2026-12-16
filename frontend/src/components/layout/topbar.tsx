"use client";

import { Building2, LogOut, Menu, UserCircle2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Link, useRouter } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { LocaleSwitcher } from "./locale-switcher";

export function Topbar({ onMenu }: { onMenu?: () => void }) {
  const t = useTranslations("Nav");
  const auth = useAuth();
  const router = useRouter();
  const [leaving, setLeaving] = useState(false);

  async function onLogout() {
    setLeaving(true);
    try {
      await auth.logout();
    } finally {
      router.replace("/login");
    }
  }

  return (
    <header className="flex h-16 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 md:px-6">
      <div className="flex min-w-0 items-center gap-2 text-sm text-slate-600">
        <button type="button" className="rounded p-1.5 hover:bg-slate-100 md:hidden" onClick={onMenu} aria-label={t("menu")}>
          <Menu className="size-5" />
        </button>
        <Building2 className="size-4 shrink-0" aria-hidden />
        <label htmlFor="company-switcher" className="hidden whitespace-nowrap lg:inline">
          {t("companySwitcher")}:
        </label>
        {auth.companies.length > 0 ? (
          <select
            id="company-switcher"
            value={auth.company?.id ?? ""}
            onChange={(e) => {
              auth.setCompany(e.target.value);
              router.refresh();
            }}
            className="min-w-0 max-w-[14rem] truncate rounded-md border border-slate-300 bg-white px-2 py-1 text-slate-800"
          >
            {auth.companies.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        ) : (
          <span className="truncate rounded-md border border-dashed border-slate-300 px-2 py-1 text-slate-500">
            {t("noCompany")}
          </span>
        )}
      </div>
      <div className="flex items-center gap-3 md:gap-4">
        <LocaleSwitcher />
        <Link href="/account" className="hidden items-center gap-1.5 text-sm text-slate-700 hover:text-navy-700 sm:inline-flex">
          <UserCircle2 className="size-4" aria-hidden />
          <span className="max-w-[10rem] truncate">{auth.me?.full_name}</span>
        </Link>
        <button
          type="button"
          onClick={onLogout}
          disabled={leaving}
          className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-red-600"
          title={t("logout")}
        >
          <LogOut className="size-4" aria-hidden />
          <span className="hidden sm:inline">{t("logout")}</span>
        </button>
      </div>
    </header>
  );
}
