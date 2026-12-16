import { getTranslations, setRequestLocale } from "next-intl/server";
import { Link } from "@/i18n/navigation";

export default async function LoginPage({ params }: PageProps<"/[locale]/login">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations();

  // Đợt 3: nối form với POST /api/v1/auth/login (react-hook-form + zod).
  return (
    <div className="w-full max-w-sm rounded-2xl bg-white p-8 shadow-xl">
      <div className="mb-6 text-center">
        <span className="mx-auto mb-3 inline-flex size-12 items-center justify-center rounded-lg bg-navy-800 font-bold text-gold-400">
          DC
        </span>
        <h1 className="text-xl font-semibold text-navy-800">{t("Auth.loginTitle")}</h1>
        <p className="text-sm text-slate-500">{t("App.name")}</p>
      </div>
      <form className="space-y-4">
        <label className="block text-sm">
          <span className="mb-1 block text-slate-700">{t("Auth.email")}</span>
          <input type="email" disabled className="w-full rounded-md border border-slate-300 px-3 py-2" />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-700">{t("Auth.password")}</span>
          <input type="password" disabled className="w-full rounded-md border border-slate-300 px-3 py-2" />
        </label>
        <button
          type="button"
          disabled
          className="w-full rounded-md bg-navy-800 py-2 font-medium text-white opacity-60"
        >
          {t("Auth.submit")}
        </button>
        <p className="text-center text-xs text-amber-700">{t("Auth.notYet")}</p>
      </form>
      <div className="mt-4 text-center">
        <Link href="/forgot-password" className="text-sm text-gold-600 hover:underline">
          {t("Auth.forgot")}
        </Link>
      </div>
    </div>
  );
}
