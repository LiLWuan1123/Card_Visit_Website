import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ProfileWizard } from "@/components/profiles/profile-wizard";

export async function generateMetadata({ params }: PageProps<"/[locale]/profiles/[id]/edit">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("profiles") };
}

export default async function Page({ params }: PageProps<"/[locale]/profiles/[id]/edit">) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  return <ProfileWizard key={id} mode="edit" basePath="/profiles" profileId={id} />;
}
