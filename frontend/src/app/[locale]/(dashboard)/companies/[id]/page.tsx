import { setRequestLocale } from "next-intl/server";
import { CompanyDetailView } from "@/components/companies/company-detail-view";

export default async function Page({ params }: PageProps<"/[locale]/companies/[id]">) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  return <CompanyDetailView companyId={id} />;
}
