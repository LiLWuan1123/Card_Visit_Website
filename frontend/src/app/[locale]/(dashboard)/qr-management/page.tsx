import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { QrListView } from "@/components/qr/qr-list-view";

export async function generateMetadata({ params }: PageProps<"/[locale]/qr-management">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("qr") };
}

export default async function Page({ params }: PageProps<"/[locale]/qr-management">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <QrListView />;
}
