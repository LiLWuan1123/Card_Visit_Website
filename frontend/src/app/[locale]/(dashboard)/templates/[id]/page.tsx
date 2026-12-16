import { setRequestLocale } from "next-intl/server";
import { TemplateDetailView } from "@/components/templates/template-detail-view";

export default async function Page({ params }: PageProps<"/[locale]/templates/[id]">) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  return <TemplateDetailView templateId={id} />;
}
