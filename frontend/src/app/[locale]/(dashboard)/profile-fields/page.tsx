import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ProfileFieldsView } from "@/components/profiles/profile-fields-view";

export async function generateMetadata({ params }: PageProps<"/[locale]/profile-fields">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("profileFields") };
}

export default async function Page({ params }: PageProps<"/[locale]/profile-fields">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <ProfileFieldsView />;
}
