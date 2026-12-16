import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { AuditView } from "@/components/audit/audit-view";

export async function generateMetadata({ params }: PageProps<"/[locale]/audit-logs">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Nav" });
  return { title: t("auditLogs") };
}

export default async function Page({ params }: PageProps<"/[locale]/audit-logs">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <AuditView />;
}
