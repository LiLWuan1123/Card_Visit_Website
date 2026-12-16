import { getTranslations, setRequestLocale } from "next-intl/server";

// Trang công khai (SSR). Đợt 5: gọi GET /api/v1/public/cards/{token}, ghi lượt quét,
// hiển thị trạng thái SUSPENDED / REVOKED / EXPIRED / LEFT_COMPANY.
export default async function PublicCardPage({ params }: PageProps<"/[locale]/card/[token]">) {
  const { locale, token } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("PublicCard");
  return (
    <main className="flex min-h-screen items-center justify-center bg-navy-900 p-4">
      <div className="w-full max-w-sm rounded-2xl bg-white p-8 text-center shadow-xl">
        <h1 className="mb-2 text-xl font-semibold text-navy-800">{t("title")}</h1>
        <p className="text-sm text-slate-600">{t("placeholder")}</p>
        <p className="mt-4 break-all font-mono text-xs text-slate-400">{t("token", { token })}</p>
      </div>
    </main>
  );
}
