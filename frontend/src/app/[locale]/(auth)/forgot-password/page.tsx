import { getTranslations, setRequestLocale } from "next-intl/server";
import { Link } from "@/i18n/navigation";

// Quyết định #9: không có reset qua email; Super Admin đặt lại hộ.
export default async function ForgotPasswordPage({ params }: PageProps<"/[locale]/forgot-password">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("Auth");
  return (
    <div className="w-full max-w-sm space-y-4 rounded-2xl bg-white p-8 text-center shadow-xl">
      <h1 className="text-xl font-semibold text-navy-800">{t("forgotTitle")}</h1>
      <p className="text-sm text-slate-600">{t("forgotHelp")}</p>
      <Link href="/login" className="inline-block text-sm font-medium text-gold-600 hover:underline">
        {t("backToLogin")}
      </Link>
    </div>
  );
}
