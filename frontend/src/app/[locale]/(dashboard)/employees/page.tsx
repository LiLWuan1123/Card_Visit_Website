import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { EmployeesView } from "@/components/companies/current-company-views";

export async function generateMetadata({ params }: PageProps<"/[locale]/employees">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("employees") };
}

export default async function Page({ params }: PageProps<"/[locale]/employees">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <EmployeesView />;
}
