import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { AdminProfilesView } from "@/components/profiles/admin-profiles-view";

export async function generateMetadata({ params }: PageProps<"/[locale]/profiles">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("profiles") };
}

export default async function Page({ params }: PageProps<"/[locale]/profiles">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <AdminProfilesView />;
}
