import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { MyCardsView } from "@/components/profiles/my-cards-view";

export async function generateMetadata({ params }: PageProps<"/[locale]/my-cards">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("myCards") };
}

export default async function Page({ params }: PageProps<"/[locale]/my-cards">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <MyCardsView />;
}
