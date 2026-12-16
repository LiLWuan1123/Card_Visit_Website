import { setRequestLocale } from "next-intl/server";
import { UserDetailView } from "@/components/users/user-detail-view";

export default async function Page({ params }: PageProps<"/[locale]/users/[id]">) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  return <UserDetailView userId={id} />;
}
