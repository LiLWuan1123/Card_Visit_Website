import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ProfileWizard } from "@/components/profiles/profile-wizard";

export async function generateMetadata({ params }: PageProps<"/[locale]/my-cards/new">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("myCards") };
}

export default async function Page({ params, searchParams }: PageProps<"/[locale]/my-cards/new">) {
  const { locale } = await params;
  const { company } = await searchParams;
  setRequestLocale(locale);
  const companyId = typeof company === "string" ? company : undefined;
  return <ProfileWizard key={companyId} mode="create" basePath="/my-cards" companyId={companyId} />;
}
