import { redirect } from "@/i18n/navigation";

export default async function Home({ params }: PageProps<"/[locale]">) {
  const { locale } = await params;
  // Đợt 3: chưa đăng nhập thì chuyển tới /login.
  redirect({ href: "/dashboard", locale });
}
