"use client";

import { Plus, Trash2 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";
import { Button, Input, Select, Textarea } from "@/components/ui";
import { ImageUpload } from "@/components/ui/image-upload";
import type { EffectiveField, FieldGroupCode, FieldValue, LinkItem, ProfileData } from "@/lib/types";

/** Nhóm dữ liệu trong snapshot hồ sơ (database-design.md mục 5). */
export const GROUP_KEY: Record<FieldGroupCode, "personal" | "business" | "contact" | "extra"> = {
  PERSONAL: "personal",
  BUSINESS: "business",
  CONTACT: "contact",
  EXTRA: "extra",
};

/** Nhãn trường theo ngôn ngữ giao diện. */
export function useFieldLabel() {
  const locale = useLocale() as "vi" | "en";
  return useCallback(
    (f: Pick<EffectiveField, "label_i18n" | "field_key"> | undefined, key?: string) =>
      f ? f.label_i18n[locale] || f.label_i18n.vi || f.field_key : (key ?? ""),
    [locale],
  );
}

export function isEmptyValue(v: unknown): boolean {
  return v === null || v === undefined || (typeof v === "string" && v.trim() === "") || (Array.isArray(v) && v.length === 0);
}

const inputType: Partial<Record<EffectiveField["field_type"], string>> = {
  EMAIL: "email",
  PHONE: "tel",
  URL: "url",
};

/** Ô nhập cho một trường động theo field_type. */
export function FieldInput({
  id,
  field,
  value,
  disabled,
  onChange,
}: {
  id: string;
  field: EffectiveField;
  value: FieldValue;
  disabled?: boolean;
  onChange: (v: FieldValue) => void;
}) {
  const t = useTranslations("Profiles");
  const maxLength = field.validation_rules.max_length;
  switch (field.field_type) {
    case "TEXTAREA":
      return (
        <Textarea id={id} rows={4} maxLength={maxLength ?? 2000} disabled={disabled} value={(value as string) ?? ""} onChange={(e) => onChange(e.target.value)} />
      );
    case "IMAGE":
      return disabled ? (
        <ImagePreview path={value as string | null} />
      ) : (
        <ImageUpload value={(value as string) || null} onChange={(p) => onChange(p)} />
      );
    case "SELECT":
      return (
        <Select id={id} disabled={disabled} value={(value as string) ?? ""} onChange={(e) => onChange(e.target.value)}>
          <option value="">{t("selectNone")}</option>
          {(field.validation_rules.options ?? []).map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </Select>
      );
    case "MULTI_TEXT": {
      const list = Array.isArray(value) ? (value as string[]) : [];
      return (
        <Textarea
          id={id}
          rows={3}
          disabled={disabled}
          placeholder={t("multiTextHint")}
          value={list.join("\n")}
          onChange={(e) => onChange(e.target.value.split("\n"))}
        />
      );
    }
    case "LINKS":
      return <LinksInput value={Array.isArray(value) ? (value as LinkItem[]) : []} disabled={disabled} onChange={onChange} max={field.validation_rules.max_items ?? 10} />;
    default:
      return (
        <Input
          id={id}
          type={inputType[field.field_type] ?? "text"}
          maxLength={maxLength ?? 255}
          disabled={disabled}
          placeholder={field.field_type === "URL" ? "https://" : undefined}
          value={(value as string) ?? ""}
          onChange={(e) => onChange(e.target.value)}
        />
      );
  }
}

function LinksInput({ value, disabled, max, onChange }: { value: LinkItem[]; disabled?: boolean; max: number; onChange: (v: LinkItem[]) => void }) {
  const t = useTranslations("Profiles");
  const update = (i: number, patch: Partial<LinkItem>) => onChange(value.map((l, j) => (j === i ? { ...l, ...patch } : l)));
  return (
    <div className="space-y-2">
      {value.map((link, i) => (
        <div key={i} className="flex gap-2">
          <Input className="w-1/3" placeholder={t("linkLabel")} disabled={disabled} value={link.label} onChange={(e) => update(i, { label: e.target.value })} />
          <Input placeholder="https://" type="url" disabled={disabled} value={link.url} onChange={(e) => update(i, { url: e.target.value })} />
          {!disabled && (
            <Button variant="ghost" size="sm" aria-label={t("removeLink")} onClick={() => onChange(value.filter((_, j) => j !== i))}>
              <Trash2 className="size-4" />
            </Button>
          )}
        </div>
      ))}
      {!disabled && value.length < max && (
        <Button variant="secondary" size="sm" onClick={() => onChange([...value, { label: "", url: "" }])}>
          <Plus className="size-3.5" /> {t("addLink")}
        </Button>
      )}
    </div>
  );
}

function ImagePreview({ path }: { path: string | null }) {
  if (!path) return <span className="text-sm text-slate-400">—</span>;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={path} alt="" className="size-16 rounded-lg border border-slate-200 object-cover" />;
}

/** Giá trị hiển thị (chỉ đọc). */
export function FieldValueView({ field, value }: { field?: EffectiveField; value: unknown }) {
  if (isEmptyValue(value)) return <span className="text-slate-400">—</span>;
  if (field?.field_type === "IMAGE") return <ImagePreview path={value as string} />;
  if (Array.isArray(value)) {
    if (value.length && typeof value[0] === "object") {
      return (
        <ul className="space-y-0.5">
          {(value as LinkItem[]).map((l, i) => (
            <li key={i}>
              <a href={l.url} target="_blank" rel="noreferrer noopener" className="text-gold-600 hover:underline">
                {l.label || l.url}
              </a>
            </li>
          ))}
        </ul>
      );
    }
    return <span>{(value as string[]).join(", ")}</span>;
  }
  if (field?.field_type === "URL")
    return (
      <a href={String(value)} target="_blank" rel="noreferrer noopener" className="break-all text-gold-600 hover:underline">
        {String(value)}
      </a>
    );
  return <span className="whitespace-pre-line break-words">{String(value)}</span>;
}

/** Bảng dữ liệu hồ sơ theo nhóm (dùng cho phiên bản hiện tại và bản cũ). */
export function ProfileDataView({ data, fields }: { data: ProfileData; fields: EffectiveField[] }) {
  const t = useTranslations("Profiles");
  const label = useFieldLabel();
  const byKey = new Map(fields.map((f) => [f.field_key, f]));
  const groups = ["personal", "business", "contact", "extra"] as const;
  return (
    <div className="grid gap-5 md:grid-cols-2">
      {groups.map((g) => {
        const entries = Object.entries(data[g] ?? {}).filter(([k]) => byKey.get(k)?.is_enabled !== false);
        if (!entries.length) return null;
        // Theo thứ tự cấu hình của công ty.
        entries.sort(([a], [b]) => (byKey.get(a)?.display_order ?? 9999) - (byKey.get(b)?.display_order ?? 9999));
        return (
          <div key={g}>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{t(`group.${g}`)}</h3>
            <dl className="space-y-2 text-sm">
              {entries.map(([k, v]) => {
                const vis = data.visibility?.[k];
                return (
                  <div key={k} className="grid grid-cols-[9rem_1fr] gap-2">
                    <dt className="text-slate-500">
                      {label(byKey.get(k), k)}
                      {vis && (!vis.card || !vis.public) && (
                        <span className="block text-[11px] text-slate-400">
                          {!vis.card && !vis.public ? t("hiddenBoth") : !vis.card ? t("hiddenCard") : t("hiddenPublic")}
                        </span>
                      )}
                    </dt>
                    <dd className="min-w-0 text-slate-900">
                      <FieldValueView field={byKey.get(k)} value={v} />
                    </dd>
                  </div>
                );
              })}
            </dl>
          </div>
        );
      })}
    </div>
  );
}
