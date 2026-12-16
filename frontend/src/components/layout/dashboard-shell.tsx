"use client";

import { ShieldAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Spinner } from "@/components/ui";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { findNavItem } from "./nav-items";
import { Sidebar } from "./sidebar";
import { Topbar } from "./topbar";

/** Khung dashboard: chỉ hiển thị khi đã đăng nhập và đã đổi mật khẩu bắt buộc. */
export function DashboardShell({ children }: { children: React.ReactNode }) {
  const auth = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const t = useTranslations("Common");
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (auth.status === "anonymous") {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    } else if (auth.me?.must_change_password) {
      router.replace("/change-password");
    }
  }, [auth.status, auth.me?.must_change_password, pathname, router]);

  if (auth.status !== "authenticated" || auth.me?.must_change_password) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner className="size-8" />
      </div>
    );
  }

  const item = findNavItem(`/${pathname.split("/")[1] ?? ""}`);
  const forbidden = item?.adminOnly && !auth.isSuperAdmin;

  return (
    <div className="flex min-h-screen">
      <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onMenu={() => setMenuOpen(true)} />
        <main className="flex-1 p-4 md:p-8">
          {forbidden ? (
            <div className="mx-auto flex max-w-lg flex-col items-center gap-3 rounded-xl border border-slate-200 bg-white p-10 text-center">
              <ShieldAlert className="size-10 text-red-500" aria-hidden />
              <h1 className="text-lg font-semibold text-navy-800">{t("forbiddenTitle")}</h1>
              <p className="text-sm text-slate-600">{t("forbiddenText")}</p>
              <Link href="/dashboard" className="text-sm font-medium text-gold-600 hover:underline">
                {t("backToDashboard")}
              </Link>
            </div>
          ) : (
            children
          )}
        </main>
      </div>
    </div>
  );
}
