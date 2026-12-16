import { Construction } from "lucide-react";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { findNavItem } from "@/components/layout/nav-items";
import { Link } from "@/i18n/navigation";

// Trang tạm cho các màn hình của Đợt 3–6; mỗi đợt thay bằng thư mục route thật.
export default async function ComingSoonPage({ params }: PageProps<"/[locale]/[...slug]">) {
  const { locale, slug } = await params;
  setRequestLocale(locale);
  const item = findNavItem(`/${slug[0]}`);
  if (!item || slug.length > 1) notFound();

  const t = await getTranslations();
  return (
    <div className="mx-auto flex max-w-lg flex-col items-center gap-3 rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
      <Construction className="size-10 text-gold-500" aria-hidden />
      <h1 className="text-xl font-semibold text-navy-800">{t(`Nav.${item.key}`)}</h1>
      <p className="text-sm text-slate-600">
        {t("ComingSoon.description", { phase: t("Dashboard.phase", { n: item.phase }) })}
      </p>
      <Link href="/dashboard" className="text-sm font-medium text-gold-600 hover:underline">
        {t("ComingSoon.back")}
      </Link>
    </div>
  );
}
