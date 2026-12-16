import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { PublicCardView, PublicStateView } from "@/components/public-card/public-card-view";
import { getPublicCard } from "@/lib/public-card";

// Trang danh thiếp công khai (SSR, không cần đăng nhập). Mỗi lần mở trang backend ghi
// một lượt quét kèm IP. Không cho công cụ tìm kiếm lập chỉ mục.
export async function generateMetadata({ params }: PageProps<"/[locale]/card/[token]">): Promise<Metadata> {
  const { locale, token } = await params;
  const t = await getTranslations({ locale, namespace: "PublicCard" });
  const data = await getPublicCard(token);
  const card = data?.state === "ACTIVE" ? data.card : null;
  return {
    title: card ? { absolute: t("metaTitle", { name: card.full_name }) } : t("title"),
    description: card ? [card.position_name, card.company.name].filter(Boolean).join(" · ") : undefined,
    robots: { index: false, follow: false },
    referrer: "no-referrer",
  };
}

export default async function PublicCardPage({ params }: PageProps<"/[locale]/card/[token]">) {
  const { locale, token } = await params;
  setRequestLocale(locale);
  const data = await getPublicCard(token);
  if (data?.state === "ACTIVE" && data.card) {
    return <PublicCardView card={data.card} token={token} locale={locale} />;
  }
  return <PublicStateView data={data} />;
}
