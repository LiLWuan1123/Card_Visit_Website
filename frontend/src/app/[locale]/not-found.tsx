import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";

export default function NotFound() {
  const t = useTranslations("NotFound");
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 p-6">
      <p className="text-6xl font-bold text-navy-700">404</p>
      <h1 className="text-lg text-slate-700">{t("title")}</h1>
      <Link href="/" className="text-sm font-medium text-gold-600 hover:underline">
        {t("back")}
      </Link>
    </main>
  );
}
