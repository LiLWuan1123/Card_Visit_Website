"use client";

import { ArrowLeft, ArrowUp, CopyPlus, Rocket, Save, Trash2, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Badge, Button, Card, ConfirmDialog, Field, Input, LoadingBlock, PageHeader, Select, Table, Td } from "@/components/ui";
import { Link } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { BackLayout, CardTemplateDetail, FrontLayout, SideConfig, TemplateConfig, TemplateVersion } from "@/lib/types";
import { CardPair, PreviewPlaceholder, usePreview } from "./card-preview";
import { TemplateStatusBadge } from "./templates-view";

const FRONT_LAYOUTS: FrontLayout[] = ["classic", "centered", "band", "split"];
const BACK_LAYOUTS: BackLayout[] = ["qr_right", "qr_center", "logo_center"];
// Trường in được lên danh thiếp (ảnh đại diện bật bằng "Hiện ảnh đại diện").
const FIELD_KEYS = [
  "full_name",
  "position_name",
  "department_name",
  "company_name",
  "brand_name",
  "office_address",
  "phone",
  "work_email",
  "website",
  "zalo",
  "whatsapp",
  "linkedin",
  "facebook",
  "google_maps",
  "employee_code",
  "bio",
  "expertise",
  "services",
] as const;
const MAX_FIELDS = 10;

/** /templates/[id] (Super Admin): thông tin mẫu, sửa bản nháp với xem trước trực tiếp, phát hành, version. */
export function TemplateDetailView({ templateId }: { templateId: string }) {
  const t = useTranslations("Templates");
  const errorMessage = useErrorMessage();
  const res = useApi<CardTemplateDetail>(`/templates/${templateId}`, { noCompany: true });
  const tpl = res.data;
  if (res.error) return <Alert>{errorMessage(res.error)}</Alert>;
  if (!tpl) return <LoadingBlock />;
  const draft = tpl.versions.find((v) => !v.published_at) ?? null;
  const current = tpl.versions.find((v) => v.is_current) ?? null;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <Link href="/templates" className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-navy-700">
        <ArrowLeft className="size-4" /> {t("backToList")}
      </Link>
      <PageHeader
        title={
          <span className="flex items-center gap-3">
            {tpl.name} <TemplateStatusBadge status={tpl.status} />
          </span>
        }
        description={
          <span>
            <span className="font-mono">{tpl.code}</span> · {tpl.scope === "SYSTEM" ? t("scope_SYSTEM") : `${t("scope_COMPANY")} – ${tpl.company_name}`} ·{" "}
            {t("profilesUsing", { n: tpl.profile_count })}
          </span>
        }
      />
      {draft ? (
        <DraftEditor key={draft.id} template={tpl} draft={draft} onChanged={res.setData} />
      ) : (
        <PublishedPreview template={tpl} version={current} onChanged={res.setData} />
      )}
      <InfoCard key={tpl.updated_at} template={tpl} onChanged={res.setData} />
      <VersionsTable template={tpl} onChanged={res.setData} />
    </div>
  );
}

function PublishedPreview({ template, version, onChanged }: { template: CardTemplateDetail; version: TemplateVersion | null; onChanged: (t: CardTemplateDetail) => void }) {
  const t = useTranslations("Templates");
  const errorMessage = useErrorMessage();
  const preview = usePreview(version ? { template_version_ids: [version.id], guides: true } : null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const item = preview.data?.items[0];

  async function newDraft() {
    setBusy(true);
    setError(null);
    try {
      onChanged(await api<CardTemplateDetail>(`/templates/${template.id}/versions`, { method: "POST", noCompany: true, json: {} }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card
      title={version ? t("currentVersionTitle", { n: version.version_number }) : t("preview")}
      actions={
        <Button size="sm" loading={busy} onClick={newDraft}>
          <CopyPlus className="size-4" /> {t("newVersion")}
        </Button>
      }
    >
      {error && <Alert>{error}</Alert>}
      <p className="mb-3 text-sm text-slate-600">{t("immutableNote")}</p>
      {item ? <CardPair front={item.front_html} back={item.back_html} /> : <PreviewPlaceholder />}
      <GuidesLegend />
    </Card>
  );
}

function GuidesLegend() {
  const t = useTranslations("Templates");
  return (
    <p className="mt-3 flex flex-wrap gap-4 text-xs text-slate-500">
      <span className="flex items-center gap-1.5">
        <span className="inline-block h-0 w-5 border-t border-red-600" /> {t("trimLine")}
      </span>
      <span className="flex items-center gap-1.5">
        <span className="inline-block h-0 w-5 border-t border-dashed border-blue-600" /> {t("safeLine")}
      </span>
    </p>
  );
}

function DraftEditor({ template, draft, onChanged }: { template: CardTemplateDetail; draft: TemplateVersion; onChanged: (t: CardTemplateDetail) => void }) {
  const t = useTranslations("Templates");
  const errorMessage = useErrorMessage();
  const { company } = useAuth();
  const [config, setConfig] = useState<TemplateConfig>(draft.config);
  const [note, setNote] = useState(draft.change_note ?? "");
  const [bleed, setBleed] = useState(false);
  const [sample, setSample] = useState<"sample" | "company">("sample");
  const [busy, setBusy] = useState<"save" | "publish" | "discard" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [confirmPublish, setConfirmPublish] = useState(false);
  const [applyToProfiles, setApplyToProfiles] = useState(false);
  const [confirmDiscard, setConfirmDiscard] = useState(false);
  const previewCompany = sample === "company" ? (template.company_id ?? company?.id) : undefined;
  const preview = usePreview({ config, guides: true, bleed_mm: bleed ? 2 : 0, ...(previewCompany ? { company_id: previewCompany } : {}) });
  const item = preview.data?.items[0];
  const dirty = JSON.stringify(config) !== JSON.stringify(draft.config) || note !== (draft.change_note ?? "");

  async function save(): Promise<boolean> {
    setBusy("save");
    setError(null);
    try {
      onChanged(await api<CardTemplateDetail>(`/templates/${template.id}/versions/${draft.id}`, { method: "PUT", noCompany: true, json: { config, change_note: note || null } }));
      setSaved(true);
      return true;
    } catch (err) {
      setError(errorMessage(err));
      return false;
    } finally {
      setBusy(null);
    }
  }

  async function publish() {
    if (dirty && !(await save())) return;
    setBusy("publish");
    setError(null);
    try {
      onChanged(
        await api<CardTemplateDetail>(`/templates/${template.id}/versions/${draft.id}/publish`, {
          method: "POST",
          noCompany: true,
          json: { apply_to_profiles: applyToProfiles },
        }),
      );
      setConfirmPublish(false);
    } catch (err) {
      setError(errorMessage(err));
      setConfirmPublish(false);
    } finally {
      setBusy(null);
    }
  }

  async function discard() {
    setBusy("discard");
    setError(null);
    try {
      onChanged(await api<CardTemplateDetail>(`/templates/${template.id}/versions/${draft.id}`, { method: "DELETE", noCompany: true }));
    } catch (err) {
      setError(errorMessage(err));
      setConfirmDiscard(false);
    } finally {
      setBusy(null);
    }
  }

  const setSide = <K extends "front" | "back">(side: K, patch: Partial<TemplateConfig[K]>) => {
    setSaved(false);
    setConfig((c) => ({ ...c, [side]: { ...c[side], ...patch } }));
  };
  const setQr = (patch: Partial<TemplateConfig["qr"]>) => {
    setSaved(false);
    setConfig((c) => ({ ...c, qr: { ...c.qr, ...patch } }));
  };

  return (
    <Card
      title={
        <span className="flex items-center gap-2">
          {t("draftTitle", { n: draft.version_number })} <Badge tone="amber">{t("status.DRAFT")}</Badge>
        </span>
      }
      actions={
        <>
          {template.current_version && (
            <Button size="sm" variant="ghost" onClick={() => setConfirmDiscard(true)}>
              <Trash2 className="size-4" /> {t("discardDraft")}
            </Button>
          )}
          <Button size="sm" variant="secondary" disabled={!dirty} loading={busy === "save"} onClick={save}>
            <Save className="size-4" /> {t("saveDraft")}
          </Button>
          <Button size="sm" loading={busy === "publish"} onClick={() => setConfirmPublish(true)}>
            <Rocket className="size-4" /> {t("publish")}
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        {error && <Alert>{error}</Alert>}
        {saved && !dirty && <Alert tone="success">{t("draftSaved")}</Alert>}
        <div className="sticky top-0 z-10 -mx-5 -mt-5 border-b border-slate-100 bg-white/95 px-5 py-4 backdrop-blur">
          <div className="mb-3 flex flex-wrap items-center gap-4 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" className="size-4 accent-navy-700" checked={bleed} onChange={(e) => setBleed(e.target.checked)} />
              {t("showBleed")}
            </label>
            {(template.company_id || company) && (
              <Select className="max-w-xs" value={sample} onChange={(e) => setSample(e.target.value as "sample" | "company")} aria-label={t("sampleData")}>
                <option value="sample">{t("sampleDataGeneric")}</option>
                <option value="company">{t("sampleDataCompany")}</option>
              </Select>
            )}
          </div>
          {!!preview.error && <Alert>{errorMessage(preview.error)}</Alert>}
          {item ? <CardPair front={item.front_html} back={item.back_html} bleedMm={bleed ? 2 : 0} loading={preview.loading} /> : <PreviewPlaceholder />}
          <GuidesLegend />
        </div>

        <div className="grid gap-5 lg:grid-cols-2">
          <SideEditor title={t("front")} side={config.front} layouts={FRONT_LAYOUTS} onChange={(p) => setSide("front", p as Partial<TemplateConfig["front"]>)} />
          <SideEditor title={t("back")} side={config.back} layouts={BACK_LAYOUTS} onChange={(p) => setSide("back", p as Partial<TemplateConfig["back"]>)} />
        </div>

        <fieldset className="rounded-lg border border-slate-200 p-4">
          <legend className="px-1 text-sm font-semibold text-navy-800">{t("qrSettings")}</legend>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field label={t("qrSide")}>
              {(id) => (
                <Select id={id} value={config.qr.side} onChange={(e) => setQr({ side: e.target.value as "front" | "back" })}>
                  <option value="back">{t("back")}</option>
                  <option value="front">{t("front")}</option>
                </Select>
              )}
            </Field>
            <Field label={t("qrSize")} hint={t("qrSizeHint")}>
              {(id) => (
                <Input id={id} type="number" min={15} max={30} step={0.5} value={config.qr.size_mm} onChange={(e) => setQr({ size_mm: Number(e.target.value) })} />
              )}
            </Field>
            <ColorField label={t("qrDark")} value={config.qr.dark_color} onChange={(v) => setQr({ dark_color: v })} />
            <ColorField label={t("qrLight")} value={config.qr.light_color} onChange={(v) => setQr({ light_color: v })} />
            <div className="sm:col-span-2 lg:col-span-4">
              <Field label={t("qrCaption")}>
                {(id) => <Input id={id} maxLength={60} value={config.qr.caption ?? ""} onChange={(e) => setQr({ caption: e.target.value || null })} />}
              </Field>
            </div>
          </div>
        </fieldset>

        <Field label={t("changeNote")}>
          {(id) => <Input id={id} maxLength={500} value={note} onChange={(e) => (setNote(e.target.value), setSaved(false))} />}
        </Field>
      </div>

      <ConfirmDialog
        open={confirmPublish}
        title={t("publishTitle", { n: draft.version_number })}
        confirmLabel={t("publish")}
        loading={busy === "publish" || busy === "save"}
        onClose={() => setConfirmPublish(false)}
        onConfirm={publish}
        message={
          <div className="space-y-3">
            <p>{t("publishMessage")}</p>
            {template.current_version && template.profile_count > 0 && (
              <label className="flex items-start gap-2">
                <input type="checkbox" className="mt-0.5 size-4 accent-navy-700" checked={applyToProfiles} onChange={(e) => setApplyToProfiles(e.target.checked)} />
                <span>{t("applyToProfiles", { n: template.profile_count })}</span>
              </label>
            )}
          </div>
        }
      />
      <ConfirmDialog
        open={confirmDiscard}
        danger
        title={t("discardDraft")}
        confirmLabel={t("discardDraft")}
        loading={busy === "discard"}
        onClose={() => setConfirmDiscard(false)}
        onConfirm={discard}
        message={t("discardMessage")}
      />
    </Card>
  );
}

function ColorField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <Field label={label}>
      {(id) => (
        <div className="flex items-center gap-2">
          <input id={id} type="color" className="h-9 w-10 cursor-pointer rounded border border-slate-300 bg-white p-0.5" value={value} onChange={(e) => onChange(e.target.value.toUpperCase())} />
          <Input
            aria-label={label}
            className="font-mono"
            maxLength={7}
            value={value}
            onChange={(e) => /^#[0-9a-fA-F]{0,6}$/.test(e.target.value) && onChange(e.target.value.toUpperCase())}
          />
        </div>
      )}
    </Field>
  );
}

function SideEditor({
  title,
  side,
  layouts,
  onChange,
}: {
  title: string;
  side: SideConfig & { layout: string };
  layouts: string[];
  onChange: (patch: Partial<SideConfig & { layout: string }>) => void;
}) {
  const t = useTranslations("Templates");
  const toggle = (key: string, on: boolean) =>
    onChange({ fields: on ? [...side.fields, key].slice(0, MAX_FIELDS) : side.fields.filter((k) => k !== key) });
  const moveUp = (i: number) => {
    if (i === 0) return;
    const next = [...side.fields];
    [next[i - 1], next[i]] = [next[i], next[i - 1]];
    onChange({ fields: next });
  };

  return (
    <fieldset className="space-y-4 rounded-lg border border-slate-200 p-4">
      <legend className="px-1 text-sm font-semibold text-navy-800">{title}</legend>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("layout")}>
          {(id) => (
            <Select id={id} value={side.layout} onChange={(e) => onChange({ layout: e.target.value })}>
              {layouts.map((l) => (
                <option key={l} value={l}>
                  {t(`layouts.${l}` as "layouts.classic")}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("font")}>
          {(id) => (
            <Select id={id} value={side.font_family} onChange={(e) => onChange({ font_family: e.target.value as "sans" | "serif" })}>
              <option value="sans">{t("fontSans")}</option>
              <option value="serif">{t("fontSerif")}</option>
            </Select>
          )}
        </Field>
        <ColorField label={t("background")} value={side.background} onChange={(v) => onChange({ background: v })} />
        <ColorField label={t("textColor")} value={side.text_color} onChange={(v) => onChange({ text_color: v })} />
        <ColorField label={t("accentColor")} value={side.accent_color} onChange={(v) => onChange({ accent_color: v })} />
        <ColorField label={t("mutedColor")} value={side.muted_color} onChange={(v) => onChange({ muted_color: v })} />
      </div>
      <div className="flex flex-wrap gap-4 text-sm">
        {(["show_logo", "show_avatar", "border"] as const).map((k) => (
          <label key={k} className="flex items-center gap-2">
            <input type="checkbox" className="size-4 accent-navy-700" checked={side[k]} onChange={(e) => onChange({ [k]: e.target.checked })} />
            {t(k)}
          </label>
        ))}
      </div>
      <div>
        <div className="mb-1 text-sm font-medium text-slate-700">{t("fieldsOnSide", { max: MAX_FIELDS })}</div>
        {side.fields.length > 0 && (
          <ol className="mb-2 flex flex-wrap gap-1.5">
            {side.fields.map((k, i) => (
              <li key={k} className="flex items-center gap-1 rounded-full bg-navy-50 py-0.5 pl-2.5 pr-1 text-xs text-navy-800">
                {i + 1}. {t(`fieldLabels.${k}` as "fieldLabels.phone")}
                <button type="button" className="rounded-full p-0.5 hover:bg-navy-100 disabled:opacity-30" disabled={i === 0} onClick={() => moveUp(i)} aria-label={t("moveUp")}>
                  <ArrowUp className="size-3" />
                </button>
                <button type="button" className="rounded-full p-0.5 hover:bg-navy-100" onClick={() => toggle(k, false)} aria-label={t("remove")}>
                  <X className="size-3" />
                </button>
              </li>
            ))}
          </ol>
        )}
        <div className="flex flex-wrap gap-1.5">
          {FIELD_KEYS.filter((k) => !side.fields.includes(k)).map((k) => (
            <button
              key={k}
              type="button"
              disabled={side.fields.length >= MAX_FIELDS}
              onClick={() => toggle(k, true)}
              className="rounded-full border border-dashed border-slate-300 px-2.5 py-0.5 text-xs text-slate-600 hover:border-navy-500 hover:text-navy-700 disabled:opacity-40"
            >
              + {t(`fieldLabels.${k}` as "fieldLabels.phone")}
            </button>
          ))}
        </div>
      </div>
    </fieldset>
  );
}

function InfoCard({ template, onChanged }: { template: CardTemplateDetail; onChanged: (t: CardTemplateDetail) => void }) {
  const t = useTranslations("Templates");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const { companies } = useAuth();
  const [name, setName] = useState(template.name);
  const [description, setDescription] = useState(template.description ?? "");
  const [sortOrder, setSortOrder] = useState(template.sort_order);
  const [toAll, setToAll] = useState(template.available_to_all);
  const [grants, setGrants] = useState<string[]>(template.granted_company_ids);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      let next = await api<CardTemplateDetail>(`/templates/${template.id}`, {
        method: "PATCH",
        noCompany: true,
        json: { name, description: description || null, sort_order: sortOrder, ...(template.scope === "SYSTEM" ? { available_to_all: toAll } : {}) },
      });
      if (template.scope === "SYSTEM" && JSON.stringify([...grants].sort()) !== JSON.stringify([...template.granted_company_ids].sort())) {
        next = await api<CardTemplateDetail>(`/templates/${template.id}/grants`, { method: "PUT", noCompany: true, json: { company_ids: grants } });
      }
      onChanged(next);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function setStatus(status: "ACTIVE" | "RETIRED") {
    setBusy(true);
    setError(null);
    try {
      onChanged(await api<CardTemplateDetail>(`/templates/${template.id}`, { method: "PATCH", noCompany: true, json: { status } }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card
      title={t("info")}
      actions={
        template.status === "RETIRED" ? (
          <Button size="sm" variant="secondary" loading={busy} onClick={() => setStatus("ACTIVE")} disabled={!template.current_version}>
            {t("reactivate")}
          </Button>
        ) : template.status === "ACTIVE" ? (
          <Button size="sm" variant="secondary" loading={busy} onClick={() => setStatus("RETIRED")}>
            {t("retire")}
          </Button>
        ) : null
      }
    >
      <div className="space-y-4">
        {error && <Alert>{error}</Alert>}
        {template.status === "RETIRED" && <Alert tone="info">{t("retiredHelp")}</Alert>}
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label={t("name")} required>
            {(id) => <Input id={id} maxLength={255} value={name} onChange={(e) => setName(e.target.value)} />}
          </Field>
          <Field label={t("descriptionLabel")}>
            {(id) => <Input id={id} maxLength={500} value={description} onChange={(e) => setDescription(e.target.value)} />}
          </Field>
          <Field label={t("sortOrder")}>
            {(id) => <Input id={id} type="number" min={0} value={sortOrder} onChange={(e) => setSortOrder(Number(e.target.value))} />}
          </Field>
        </div>
        {template.scope === "SYSTEM" && (
          <div className="space-y-2 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" className="size-4 accent-navy-700" checked={toAll} onChange={(e) => setToAll(e.target.checked)} />
              {t("availableToAll")}
            </label>
            {!toAll && (
              <div className="rounded-lg border border-slate-200 p-3">
                <div className="mb-2 font-medium text-slate-700">{t("grantedCompanies")}</div>
                <div className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
                  {companies.map((c) => (
                    <label key={c.id} className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        className="size-4 accent-navy-700"
                        checked={grants.includes(c.id)}
                        onChange={(e) => setGrants((g) => (e.target.checked ? [...g, c.id] : g.filter((x) => x !== c.id)))}
                      />
                      {c.name}
                    </label>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
        <div className="flex justify-end">
          <Button loading={busy} onClick={save} disabled={!name.trim()}>
            {tc("save")}
          </Button>
        </div>
      </div>
    </Card>
  );
}

function VersionsTable({ template, onChanged }: { template: CardTemplateDetail; onChanged: (t: CardTemplateDetail) => void }) {
  const t = useTranslations("Templates");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const hasDraft = template.versions.some((v) => !v.published_at);

  async function copyFrom(v: TemplateVersion) {
    setBusy(v.id);
    setError(null);
    try {
      onChanged(await api<CardTemplateDetail>(`/templates/${template.id}/versions`, { method: "POST", noCompany: true, json: { from_version_id: v.id } }));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card title={t("versions")}>
      {error && <Alert>{error}</Alert>}
      <Table head={[t("version"), t("publishedAt"), t("changeNote"), t("profiles"), t("createdBy"), ""]}>
        {template.versions.map((v) => (
          <tr key={v.id}>
            <Td className="whitespace-nowrap font-medium">
              v{v.version_number}{" "}
              {v.is_current && <Badge tone="green">{t("current")}</Badge>}
              {!v.published_at && <Badge tone="amber">{t("status.DRAFT")}</Badge>}
            </Td>
            <Td className="whitespace-nowrap text-slate-600">{fmt(v.published_at)}</Td>
            <Td className="text-slate-600">{v.change_note || "—"}</Td>
            <Td className="text-right tabular-nums">{v.profile_count}</Td>
            <Td className="text-slate-600">{v.created_by_name || "—"}</Td>
            <Td className="text-right">
              {v.published_at && !hasDraft && (
                <Button size="sm" variant="ghost" loading={busy === v.id} onClick={() => copyFrom(v)}>
                  <CopyPlus className="size-4" /> {t("draftFromThis")}
                </Button>
              )}
            </Td>
          </tr>
        ))}
      </Table>
    </Card>
  );
}
