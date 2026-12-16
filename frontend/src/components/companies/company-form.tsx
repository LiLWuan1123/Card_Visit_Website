"use client";

import { useTranslations } from "next-intl";
import { Field, Input, Textarea } from "@/components/ui";
import { ImageUpload } from "@/components/ui/image-upload";
import type { Company } from "@/lib/types";

export type CompanyFormState = {
  code: string;
  name: string;
  display_name: string;
  logo_path: string | null;
  website: string;
  email: string;
  phone: string;
  address: string;
  tax_code: string;
  primary_color: string;
  secondary_color: string;
};

export function companyToForm(c?: Company | null): CompanyFormState {
  const bs = (c?.brand_settings ?? {}) as Record<string, string>;
  return {
    code: c?.code ?? "",
    name: c?.name ?? "",
    display_name: c?.display_name ?? "",
    logo_path: c?.logo_path ?? null,
    website: c?.website ?? "",
    email: c?.email ?? "",
    phone: c?.phone ?? "",
    address: c?.address ?? "",
    tax_code: c?.tax_code ?? "",
    primary_color: bs.primary_color ?? "#14233f",
    secondary_color: bs.secondary_color ?? "#c9a13b",
  };
}

export function formToPayload(f: CompanyFormState, base?: Company | null) {
  const opt = (v: string) => v.trim() || null;
  return {
    code: f.code.trim(),
    name: f.name.trim(),
    display_name: opt(f.display_name),
    logo_path: f.logo_path,
    website: opt(f.website),
    email: opt(f.email),
    phone: opt(f.phone),
    address: opt(f.address),
    tax_code: opt(f.tax_code),
    brand_settings: { ...(base?.brand_settings ?? {}), primary_color: f.primary_color, secondary_color: f.secondary_color },
  };
}

export function CompanyForm({ value, onChange }: { value: CompanyFormState; onChange: (v: CompanyFormState) => void }) {
  const t = useTranslations("Companies");
  const set = (patch: Partial<CompanyFormState>) => onChange({ ...value, ...patch });
  const text = (key: keyof CompanyFormState, label: string, opts: { required?: boolean; type?: string; hint?: string } = {}) => (
    <Field label={label} required={opts.required} hint={opts.hint}>
      {(id) => (
        <Input id={id} type={opts.type ?? "text"} value={(value[key] as string) ?? ""} onChange={(e) => set({ [key]: e.target.value })} />
      )}
    </Field>
  );
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {text("code", t("code"), { required: true, hint: t("codeHint") })}
      {text("name", t("name"), { required: true })}
      {text("display_name", t("displayName"), { hint: t("displayNameHint") })}
      {text("tax_code", t("taxCode"))}
      {text("website", t("website"), { type: "url" })}
      {text("email", t("email"), { type: "email" })}
      {text("phone", t("phone"))}
      <div className="sm:col-span-2">
        <Field label={t("address")}>
          {(id) => <Textarea id={id} rows={2} value={value.address} onChange={(e) => set({ address: e.target.value })} />}
        </Field>
      </div>
      <div className="sm:col-span-2">
        <p className="mb-1 text-sm font-medium text-slate-700">{t("logo")}</p>
        <ImageUpload value={value.logo_path} onChange={(path) => set({ logo_path: path })} />
      </div>
      <Field label={t("primaryColor")}>
        {(id) => (
          <div className="flex items-center gap-2">
            <input id={id} type="color" value={value.primary_color} onChange={(e) => set({ primary_color: e.target.value })} className="h-9 w-12 rounded border border-slate-300" />
            <code className="text-xs text-slate-500">{value.primary_color}</code>
          </div>
        )}
      </Field>
      <Field label={t("secondaryColor")}>
        {(id) => (
          <div className="flex items-center gap-2">
            <input id={id} type="color" value={value.secondary_color} onChange={(e) => set({ secondary_color: e.target.value })} className="h-9 w-12 rounded border border-slate-300" />
            <code className="text-xs text-slate-500">{value.secondary_color}</code>
          </div>
        )}
      </Field>
    </div>
  );
}
