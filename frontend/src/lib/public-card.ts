import { headers } from "next/headers";
import { cache } from "react";
import type { PublicCardResponse } from "./types";

/**
 * Gọi GET /public/cards/{token} từ server Next.js, chuyển tiếp IP / user agent / referer
 * của người quét để backend ghi lượt quét đúng. `cache` ⇒ generateMetadata và trang dùng
 * chung 1 lần gọi (1 lượt quét / lần mở trang).
 *
 * Điều hướng phía client (đổi ngôn ngữ) gửi header `rsc` ⇒ không tính thêm lượt quét.
 */
export const getPublicCard = cache(async (token: string): Promise<PublicCardResponse | null> => {
  const h = await headers();
  const forward: Record<string, string> = { Accept: "application/json" };
  const realIp = h.get("x-real-ip");
  const forwardedFor = h.get("x-forwarded-for");
  if (realIp) forward["X-Real-IP"] = realIp;
  if (forwardedFor) forward["X-Forwarded-For"] = forwardedFor;
  for (const name of ["user-agent", "referer"]) {
    const value = h.get(name);
    if (value) forward[name] = value;
  }
  const isNavigation = h.has("rsc") || h.has("next-router-prefetch");
  const base = process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000";
  const qs = isNavigation ? "?track=false" : "";
  try {
    const res = await fetch(`${base}/api/v1/public/cards/${encodeURIComponent(token)}${qs}`, {
      headers: forward,
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as PublicCardResponse;
  } catch {
    return null;
  }
});
