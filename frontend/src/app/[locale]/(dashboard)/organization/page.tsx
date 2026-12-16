import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { OrganizationView } from "@/components/companies/current-company-views";

export async function generateMetadata({ params }: PageProps<"/[locale]/organization">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("organization") };
}

export default async function Page({ params }: PageProps<"/[locale]/organization">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <OrganizationView />;
}
