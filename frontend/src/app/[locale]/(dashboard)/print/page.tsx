import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { PrintView } from "@/components/print/print-view";

export async function generateMetadata({ params }: PageProps<"/[locale]/print">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("print") };
}

export default async function Page({ params }: PageProps<"/[locale]/print">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <PrintView />;
}
