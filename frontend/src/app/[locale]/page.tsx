import { redirect } from "@/i18n/navigation";

export default async function Home({ params }: PageProps<"/[locale]">) {
  const { locale } = await params;
  // Chưa đăng nhập: proxy.ts chuyển tiếp về /login.
  redirect({ href: "/dashboard", locale });
}
