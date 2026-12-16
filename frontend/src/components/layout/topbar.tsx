import { Building2, LogOut } from "lucide-react";
import { useTranslations } from "next-intl";
import { LocaleSwitcher } from "./locale-switcher";

export function Topbar() {
  const t = useTranslations("Nav");
  return (
    <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 md:px-6">
      {/* Đợt 3: ô chọn công ty đang làm việc (gửi header X-Company-Id) */}
      <div className="flex items-center gap-2 text-sm text-slate-600">
        <Building2 className="size-4" aria-hidden />
        <span className="hidden sm:inline">{t("companySwitcher")}:</span>
        <span className="rounded-md border border-dashed border-slate-300 px-2 py-1 text-slate-500">
          {t("noCompany")}
        </span>
      </div>
      <div className="flex items-center gap-4">
        <LocaleSwitcher />
        <button
          type="button"
          disabled
          className="inline-flex items-center gap-1 text-sm text-slate-400"
          title={t("logout")}
        >
          <LogOut className="size-4" aria-hidden />
          <span className="hidden sm:inline">{t("logout")}</span>
        </button>
      </div>
    </header>
  );
}
