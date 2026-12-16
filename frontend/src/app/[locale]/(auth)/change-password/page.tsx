import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ChangePasswordForm } from "@/components/auth/change-password-form";

export async function generateMetadata({ params }: PageProps<"/[locale]/change-password">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Auth" });
  return { title: t("changePasswordTitle") };
}

export default async function ChangePasswordPage({ params }: PageProps<"/[locale]/change-password">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("Auth");
  return (
    <div className="w-full max-w-sm rounded-2xl bg-white p-8 shadow-xl">
      <h1 className="mb-1 text-center text-xl font-semibold text-navy-800">{t("changePasswordTitle")}</h1>
      <p className="mb-6 text-center text-sm text-slate-500">{t("changePasswordHelp")}</p>
      <ChangePasswordForm />
    </div>
  );
}
