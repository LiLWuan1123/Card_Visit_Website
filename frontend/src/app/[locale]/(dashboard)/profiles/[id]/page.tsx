import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ProfileDetailView } from "@/components/profiles/profile-detail";

export async function generateMetadata({ params }: PageProps<"/[locale]/profiles/[id]">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("profiles") };
}

export default async function Page({ params, searchParams }: PageProps<"/[locale]/profiles/[id]">) {
  const { locale, id } = await params;
  const { saved } = await searchParams;
  setRequestLocale(locale);
  return <ProfileDetailView key={id} profileId={id} basePath="/profiles" saved={saved === "1"} />;
}
