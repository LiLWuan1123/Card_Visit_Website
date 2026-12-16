import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { CompaniesView } from "@/components/companies/companies-view";

export async function generateMetadata({ params }: PageProps<"/[locale]/companies">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("companies") };
}

export default async function Page({ params }: PageProps<"/[locale]/companies">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <CompaniesView />;
}
