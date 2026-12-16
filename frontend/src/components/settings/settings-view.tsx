"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Button, Card, Field, Input, LoadingBlock, PageHeader, Textarea } from "@/components/ui";
import { useApi, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { SystemSettings } from "@/lib/types";

type SettingsResponse = { values: SystemSettings; defaults: SystemSettings };

/** /settings (Super Admin): cấu hình toàn hệ thống. */
export function SettingsView() {
  const t = useTranslations("Settings");
  const errorMessage = useErrorMessage();
  const res = useApi<SettingsResponse>("/system/settings", { noCompany: true });
  const [version, setVersion] = useState(0);
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={t("title")} description={t("description")} />
      {!!res.error && <Alert>{errorMessage(res.error)}</Alert>}
      {!res.data ? (
        <LoadingBlock />
      ) : (
        <SettingsForm
          key={version}
          data={res.data}
          onSaved={(next) => {
            res.setData(next);
            setVersion((n) => n + 1);
          }}
          saved={version > 0}
        />
      )}
    </div>
  );
}

function SettingsForm({ data, onSaved, saved }: { data: SettingsResponse; onSaved: (d: SettingsResponse) => void; saved: boolean }) {
  const t = useTranslations("Settings");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const v = data.values;
  const [form, setForm] = useState({
    public_base_url: v.public_base_url,
    qr_scan_ip_retention_months: String(v.qr_scan_ip_retention_months),
    max_upload_mb: String(v.max_upload_mb),
    left_company_message: v.left_company_message ?? "",
    support_contact: v.support_contact ?? "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }));

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const next = await api<SettingsResponse>("/system/settings", {
        method: "PATCH",
        noCompany: true,
        json: {
          public_base_url: form.public_base_url.trim(),
          qr_scan_ip_retention_months: Number(form.qr_scan_ip_retention_months),
          max_upload_mb: Number(form.max_upload_mb),
          left_company_message: form.left_company_message,
          support_contact: form.support_contact,
        },
      });
      onSaved(next);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const example = `${(form.public_base_url || data.defaults.public_base_url).replace(/\/$/, "")}/card/…`;
  return (
    <form
      className="space-y-6"
      onSubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      {saved && !error && <Alert tone="success">{t("saved")}</Alert>}
      {error && <Alert>{error}</Alert>}
      <Card title={t("qrSection")}>
        <div className="space-y-4">
          <Field label={t("publicBaseUrl")} hint={t("publicBaseUrlHint", { example })} required>
            {(id) => (
              <Input id={id} type="url" required value={form.public_base_url} onChange={(e) => set({ public_base_url: e.target.value })} placeholder={data.defaults.public_base_url} />
            )}
          </Field>
          <Field label={t("leftMessage")} hint={t("leftMessageHint")}>
            {(id) => <Textarea id={id} rows={3} maxLength={500} value={form.left_company_message} onChange={(e) => set({ left_company_message: e.target.value })} />}
          </Field>
          <Field label={t("supportContact")} hint={t("supportContactHint")}>
            {(id) => <Input id={id} maxLength={255} value={form.support_contact} onChange={(e) => set({ support_contact: e.target.value })} />}
          </Field>
        </div>
      </Card>
      <Card title={t("privacySection")}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("ipRetention")} hint={t("ipRetentionHint", { n: data.defaults.qr_scan_ip_retention_months })} required>
            {(id) => (
              <Input id={id} type="number" min={1} max={24} required value={form.qr_scan_ip_retention_months} onChange={(e) => set({ qr_scan_ip_retention_months: e.target.value })} />
            )}
          </Field>
          <Field label={t("maxUpload")} hint={t("maxUploadHint", { n: data.defaults.max_upload_mb })} required>
            {(id) => <Input id={id} type="number" min={1} max={20} required value={form.max_upload_mb} onChange={(e) => set({ max_upload_mb: e.target.value })} />}
          </Field>
        </div>
      </Card>
      <div className="flex justify-end">
        <Button type="submit" loading={busy}>
          {tc("save")}
        </Button>
      </div>
    </form>
  );
}
