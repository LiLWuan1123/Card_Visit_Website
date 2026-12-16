import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Suspense } from "react";
import { LoginForm } from "@/components/auth/login-form";
import { Link } from "@/i18n/navigation";

export async function generateMetadata({ params }: PageProps<"/[locale]/login">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Auth" });
  return { title: t("loginTitle") };
}

export default async function LoginPage({ params }: PageProps<"/[locale]/login">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations();

  return (
    <div className="w-full max-w-sm rounded-2xl bg-white p-8 shadow-xl">
      <div className="mb-6 text-center">
        <span className="mx-auto mb-3 inline-flex size-12 items-center justify-center rounded-lg bg-navy-800 font-bold text-gold-400">
          DC
        </span>
        <h1 className="text-xl font-semibold text-navy-800">{t("Auth.loginTitle")}</h1>
        <p className="text-sm text-slate-500">{t("App.name")}</p>
      </div>
      <Suspense>
        <LoginForm />
      </Suspense>
      <div className="mt-4 text-center">
        <Link href="/forgot-password" className="text-sm text-gold-600 hover:underline">
          {t("Auth.forgot")}
        </Link>
      </div>
    </div>
  );
}
