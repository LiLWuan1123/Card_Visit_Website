"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { Spinner } from "@/components/ui";
import { api } from "@/lib/session";
import type { PreviewResponse } from "@/lib/types";

const PX_PER_MM = 96 / 25.4;

/**
 * Một mặt danh thiếp: HTML do backend render (cùng bộ render với PDF) trong iframe cô lập
 * (sandbox, không chạy script), co giãn theo bề ngang khung chứa.
 */
export function CardFrame({
  html,
  title,
  bleedMm = 0,
  className = "",
}: {
  html: string;
  title: string;
  bleedMm?: number;
  className?: string;
}) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(1);
  const w = (90 + 2 * bleedMm) * PX_PER_MM;
  const h = (54 + 2 * bleedMm) * PX_PER_MM;

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const obs = new ResizeObserver(([entry]) => setScale(entry.contentRect.width / w));
    obs.observe(el);
    return () => obs.disconnect();
  }, [w]);

  return (
    <div ref={wrapRef} className={`relative w-full overflow-hidden rounded-md shadow-md ring-1 ring-slate-200 ${className}`} style={{ height: h * scale }}>
      <iframe
        title={title}
        srcDoc={html}
        sandbox=""
        scrolling="no"
        className="pointer-events-none absolute left-0 top-0 origin-top-left border-0 bg-white"
        style={{ width: w, height: h, transform: `scale(${scale})` }}
      />
    </div>
  );
}

/** Mặt trước + mặt sau cạnh nhau (xếp dọc trên màn hình hẹp). */
export function CardPair({
  front,
  back,
  bleedMm = 0,
  loading = false,
}: {
  front: string;
  back: string;
  bleedMm?: number;
  loading?: boolean;
}) {
  const t = useTranslations("Templates");
  return (
    <div className={`grid gap-4 sm:grid-cols-2 ${loading ? "opacity-60" : ""}`}>
      <figure className="space-y-1.5">
        <CardFrame html={front} title={t("front")} bleedMm={bleedMm} />
        <figcaption className="text-center text-xs text-slate-500">{t("front")}</figcaption>
      </figure>
      <figure className="space-y-1.5">
        <CardFrame html={back} title={t("back")} bleedMm={bleedMm} />
        <figcaption className="text-center text-xs text-slate-500">{t("back")}</figcaption>
      </figure>
    </div>
  );
}

export function PreviewPlaceholder() {
  return (
    <div className="flex aspect-[90/54] w-full items-center justify-center rounded-md bg-slate-100">
      <Spinner />
    </div>
  );
}

/** Gọi POST /templates/preview (trễ 350 ms sau thay đổi cuối). `body = null` ⇒ không gọi. */
export function usePreview(body: object | null, nonce: unknown = null) {
  const key = body ? JSON.stringify([body, nonce]) : null;
  const [state, setState] = useState<{ key: string | null; data: PreviewResponse | null; error: unknown }>({
    key: null,
    data: null,
    error: null,
  });
  useEffect(() => {
    if (key === null) return;
    let cancelled = false;
    const timer = setTimeout(() => {
      api<PreviewResponse>("/templates/preview", { method: "POST", noCompany: true, json: JSON.parse(key)[0] }).then(
        (data) => !cancelled && setState({ key, data, error: null }),
        (error) => !cancelled && setState((s) => ({ key, data: s.data, error })),
      );
    }, 350);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [key]);
  return {
    data: state.data,
    error: state.key === key ? state.error : null,
    loading: key !== null && state.key !== key,
  };
}
