import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ProfileWizard } from "@/components/profiles/profile-wizard";

export async function generateMetadata({ params }: PageProps<"/[locale]/profiles/new">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("profiles") };
}

export default async function Page({ params, searchParams }: PageProps<"/[locale]/profiles/new">) {
  const { locale } = await params;
  const { company, user } = await searchParams;
  setRequestLocale(locale);
  const companyId = typeof company === "string" ? company : undefined;
  const userId = typeof user === "string" ? user : undefined;
  return <ProfileWizard key={`${companyId}-${userId}`} mode="create" basePath="/profiles" companyId={companyId} userId={userId} />;
}
