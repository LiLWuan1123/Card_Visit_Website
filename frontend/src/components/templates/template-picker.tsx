"use client";

import { Check, Info } from "lucide-react";
import { useTranslations } from "next-intl";
import { Alert, Badge, LoadingBlock } from "@/components/ui";
import { useApi, useErrorMessage } from "@/lib/hooks";
import type { AvailableTemplate, PreviewItem } from "@/lib/types";
import { CardFrame, CardPair, PreviewPlaceholder, usePreview } from "./card-preview";

export type PreviewSource = {
  company_id: string;
  user_id?: string;
  profile_id?: string;
  brand_id?: string | null;
  data?: unknown;
};

/**
 * Chọn mẫu + xem trước 2 mặt bằng dữ liệu đang nhập (chưa lưu).
 * `value`: version mẫu đã chọn; rỗng ⇒ hiển thị mẫu đang dùng / mẫu mặc định.
 * `currentVersionId`: version hồ sơ đang dùng (có thể là version cũ, vẫn được giữ).
 */
export function TemplatePicker({
  source,
  value,
  currentVersionId,
  currentLabel,
  canChoose,
  onChange,
}: {
  source: PreviewSource;
  value: string;
  currentVersionId?: string | null;
  currentLabel?: string | null;
  canChoose: boolean;
  onChange: (versionId: string) => void;
}) {
  const t = useTranslations("Templates");
  const errorMessage = useErrorMessage();
  const list = useApi<AvailableTemplate[]>(`/companies/${source.company_id}/templates`, { noCompany: true });
  const templates = list.data ?? [];
  const keepOld = currentVersionId && !templates.some((x) => x.version_id === currentVersionId);
  const ids = [...(keepOld ? [currentVersionId!] : []), ...templates.map((x) => x.version_id)];
  const preview = usePreview(list.data ? { ...source, template_version_ids: ids } : null);

  const selected = value || currentVersionId || templates.find((x) => x.is_default)?.version_id || ids[0] || "";
  const byId = new Map<string, PreviewItem>((preview.data?.items ?? []).map((i) => [i.template_version_id ?? "", i]));
  const chosen = byId.get(selected);

  if (list.error) return <Alert>{errorMessage(list.error)}</Alert>;
  if (!list.data) return <LoadingBlock />;

  const options = [
    ...(keepOld ? [{ id: currentVersionId!, name: currentLabel ?? t("currentTemplate"), note: t("oldVersionKept"), isDefault: false }] : []),
    ...templates.map((x) => ({
      id: x.version_id,
      name: x.name,
      note: x.description,
      isDefault: x.is_default,
    })),
  ];

  return (
    <div className="space-y-5">
      {!!preview.error && <Alert>{errorMessage(preview.error)}</Alert>}
      {chosen?.warnings.includes("QR_SAMPLE") && (
        <Alert tone="info">
          <span className="flex items-start gap-2">
            <Info className="mt-0.5 size-4 shrink-0" />
            {t("qrSampleNotice")}
          </span>
        </Alert>
      )}
      <div>
        <h3 className="mb-2 text-sm font-semibold text-navy-800">{t("previewTwoSides")}</h3>
        {chosen ? <CardPair front={chosen.front_html} back={chosen.back_html} loading={preview.loading} /> : <PreviewPlaceholder />}
        <p className="mt-2 text-xs text-slate-500">{t("previewNote")}</p>
      </div>

      <div>
        <h3 className="mb-2 text-sm font-semibold text-navy-800">{t("chooseTemplate")}</h3>
        {!canChoose && <p className="mb-2 text-xs text-slate-500">{t("cannotChoose")}</p>}
        {options.length === 0 ? (
          <Alert tone="warning">{t("noneAvailable")}</Alert>
        ) : (
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
            {options.map((o) => {
              const item = byId.get(o.id);
              const active = o.id === selected;
              return (
                <button
                  key={o.id}
                  type="button"
                  disabled={!canChoose}
                  onClick={() => onChange(o.id)}
                  aria-pressed={active}
                  className={`group rounded-lg border p-2 text-left transition ${
                    active ? "border-navy-700 ring-2 ring-navy-700/30" : "border-slate-200 hover:border-slate-400"
                  } disabled:cursor-default`}
                >
                  {item ? <CardFrame html={item.front_html} title={o.name} className="shadow-none" /> : <PreviewPlaceholder />}
                  <div className="mt-2 flex items-start justify-between gap-1">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-medium text-slate-900">{o.name}</div>
                      {o.note && <div className="line-clamp-2 text-xs text-slate-500">{o.note}</div>}
                    </div>
                    {active && <Check className="size-4 shrink-0 text-navy-700" />}
                  </div>
                  {o.isDefault && (
                    <span className="mt-1 inline-block">
                      <Badge tone="navy">{t("default")}</Badge>
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
