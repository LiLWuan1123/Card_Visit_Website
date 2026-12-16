import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ProfileWizard } from "@/components/profiles/profile-wizard";

export async function generateMetadata({ params }: PageProps<"/[locale]/my-cards/[id]/edit">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("myCards") };
}

export default async function Page({ params }: PageProps<"/[locale]/my-cards/[id]/edit">) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  return <ProfileWizard key={id} mode="edit" basePath="/my-cards" profileId={id} />;
}
