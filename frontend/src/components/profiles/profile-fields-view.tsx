"use client";

import { ArrowDown, ArrowUp, Plus, Save } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Badge, Button, Card, Field, Input, LoadingBlock, Modal, PageHeader, Select, Table, Td, Textarea } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useApi, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { EffectiveField, FieldType, ProfileFieldsConfig } from "@/lib/types";
import { useFieldLabel } from "./fields";

/** /profile-fields (Super Admin): cấu hình trường hồ sơ của công ty đang chọn. */
export function ProfileFieldsView() {
  const tn = useTranslations("Nav");
  const t = useTranslations("ProfileFields");
  const { company } = useAuth();
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader title={tn("profileFields")} description={company ? `${company.name} · ${t("description")}` : t("description")} />
      {company ? <FieldsLoader key={company.id} companyId={company.id} /> : <Alert tone="info">{t("pickCompany")}</Alert>}
    </div>
  );
}

function FieldsLoader({ companyId }: { companyId: string }) {
  const errorMessage = useErrorMessage();
  const [tick, setTick] = useState(0);
  const config = useApi<ProfileFieldsConfig>(`/companies/${companyId}/profile-fields`, { noCompany: true }, [tick]);
  if (config.error) return <Alert>{errorMessage(config.error)}</Alert>;
  if (!config.data) return <LoadingBlock />;
  // key: dựng lại bảng khi dữ liệu đổi (khởi tạo state từ props).
  return <FieldsTable key={JSON.stringify(config.data.fields.map((f) => [f.id, f.display_order]))} companyId={companyId} initial={config.data.fields} onReload={() => setTick((n) => n + 1)} />;
}

type Row = EffectiveField;
const FLAGS = ["is_enabled", "is_required", "visible_on_card", "visible_on_public_page", "employee_can_edit"] as const;
const SIMPLE_DEFAULT: FieldType[] = ["TEXT", "TEXTAREA", "EMAIL", "PHONE", "URL", "SELECT"];

function FieldsTable({ companyId, initial, onReload }: { companyId: string; initial: Row[]; onReload: () => void }) {
  const t = useTranslations("ProfileFields");
  const tp = useTranslations("Profiles");
  const label = useFieldLabel();
  const errorMessage = useErrorMessage();
  const [rows, setRows] = useState<Row[]>(initial);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [adding, setAdding] = useState(false);
  const dirty = JSON.stringify(rows) !== JSON.stringify(initial);

  const patch = (id: string, p: Partial<Row>) => setRows((rs) => rs.map((r) => (r.id === id ? { ...r, ...p } : r)));
  const move = (i: number, d: -1 | 1) =>
    setRows((rs) => {
      const j = i + d;
      if (j < 0 || j >= rs.length) return rs;
      const next = [...rs];
      [next[i], next[j]] = [next[j], next[i]];
      return next.map((r, k) => ({ ...r, display_order: (k + 1) * 10 }));
    });

  async function save() {
    setSaving(true);
    setMessage(null);
    try {
      await api(`/companies/${companyId}/profile-fields`, {
        method: "PUT",
        noCompany: true,
        json: {
          items: rows.map((r) => ({
            field_id: r.id,
            is_enabled: r.is_enabled,
            is_required: r.is_enabled && r.is_required,
            visible_on_card: r.visible_on_card,
            visible_on_public_page: r.visible_on_public_page,
            employee_can_edit: r.employee_can_edit,
            display_order: r.display_order,
            default_value: r.default_value === "" ? null : r.default_value,
          })),
        },
      });
      setMessage({ tone: "success", text: t("saved") });
      onReload();
    } catch (err) {
      setMessage({ tone: "error", text: errorMessage(err) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card
      actions={
        <>
          <Button variant="secondary" onClick={() => setAdding(true)}>
            <Plus className="size-4" /> {t("addField")}
          </Button>
          <Button loading={saving} disabled={!dirty} onClick={save}>
            <Save className="size-4" /> {t("save")}
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        {message && <Alert tone={message.tone === "success" ? "success" : "error"}>{message.text}</Alert>}
        <p className="text-sm text-slate-600">{t("help")}</p>
        <Table head={["", t("field"), t("group"), t("enabled"), t("required"), tp("onCard"), tp("onPublic"), t("employeeEdit"), t("defaultValue")]}>
          {rows.map((r, i) => {
            const locked = r.field_key === "full_name";
            return (
              <tr key={r.id} className={r.is_enabled ? "" : "bg-slate-50 text-slate-400"}>
                <Td className="whitespace-nowrap">
                  <Button size="sm" variant="ghost" aria-label={t("moveUp")} disabled={i === 0} onClick={() => move(i, -1)}>
                    <ArrowUp className="size-3.5" />
                  </Button>
                  <Button size="sm" variant="ghost" aria-label={t("moveDown")} disabled={i === rows.length - 1} onClick={() => move(i, 1)}>
                    <ArrowDown className="size-3.5" />
                  </Button>
                </Td>
                <Td>
                  <div className="font-medium text-slate-900">{label(r)}</div>
                  <div className="text-xs text-slate-500">
                    {r.field_key} · {t(`type.${r.field_type}`)} {!r.is_system && <Badge tone="gold">{t("custom")}</Badge>}
                  </div>
                </Td>
                <Td className="whitespace-nowrap">{tp(`group.${r.group_code.toLowerCase()}` as "group.personal")}</Td>
                {FLAGS.map((flag) => {
                  // Nhóm business lấy từ tổ chức: không có "bắt buộc" / "NV được sửa".
                  const na = !r.is_input && (flag === "is_required" || flag === "employee_can_edit");
                  const disabled = na || (locked && (flag === "is_enabled" || flag === "is_required")) || (flag === "is_required" && !r.is_enabled);
                  return (
                    <Td key={flag} className="text-center">
                      {na ? (
                        <span className="text-slate-300">—</span>
                      ) : (
                        <input
                          type="checkbox"
                          className="size-4 accent-navy-700"
                          aria-label={`${label(r)} – ${t(flag)}`}
                          disabled={disabled}
                          checked={r[flag]}
                          onChange={(e) => patch(r.id, { [flag]: e.target.checked })}
                        />
                      )}
                    </Td>
                  );
                })}
                <Td>
                  {r.is_input && SIMPLE_DEFAULT.includes(r.field_type) ? (
                    <Input
                      className="min-w-[10rem]"
                      aria-label={`${label(r)} – ${t("defaultValue")}`}
                      value={(r.default_value as string) ?? ""}
                      onChange={(e) => patch(r.id, { default_value: e.target.value })}
                    />
                  ) : (
                    <span className="text-slate-300">—</span>
                  )}
                </Td>
              </tr>
            );
          })}
        </Table>
      </div>
      {adding && (
        <AddFieldModal
          onClose={() => setAdding(false)}
          onCreated={() => {
            setAdding(false);
            onReload();
          }}
        />
      )}
    </Card>
  );
}

const TYPES: FieldType[] = ["TEXT", "TEXTAREA", "EMAIL", "PHONE", "URL", "SELECT", "MULTI_TEXT", "LINKS", "IMAGE"];

function AddFieldModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const t = useTranslations("ProfileFields");
  const tc = useTranslations("Common");
  const tp = useTranslations("Profiles");
  const errorMessage = useErrorMessage();
  const [form, setForm] = useState({ field_key: "", vi: "", en: "", group_code: "CONTACT", field_type: "TEXT" as FieldType, options: "" });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const set = (p: Partial<typeof form>) => setForm((f) => ({ ...f, ...p }));

  async function submit() {
    setSaving(true);
    setError(null);
    try {
      await api("/field-definitions", {
        method: "POST",
        noCompany: true,
        json: {
          field_key: form.field_key,
          group_code: form.group_code,
          field_type: form.field_type,
          label_i18n: { vi: form.vi, en: form.en || null },
          validation_rules:
            form.field_type === "SELECT" ? { options: form.options.split("\n").map((s) => s.trim()).filter(Boolean) } : {},
        },
      });
      onCreated();
    } catch (err) {
      setError(errorMessage(err));
      setSaving(false);
    }
  }

  return (
    <Modal
      open
      title={t("addField")}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {tc("cancel")}
          </Button>
          <Button loading={saving} disabled={!form.field_key || !form.vi} onClick={submit}>
            {tc("create")}
          </Button>
        </>
      }
    >
      {error && <Alert>{error}</Alert>}
      <Alert tone="info">{t("addFieldNote")}</Alert>
      <Field label={t("labelVi")} required>
        {(id) => <Input id={id} maxLength={100} value={form.vi} onChange={(e) => set({ vi: e.target.value })} />}
      </Field>
      <Field label={t("labelEn")}>
        {(id) => <Input id={id} maxLength={100} value={form.en} onChange={(e) => set({ en: e.target.value })} />}
      </Field>
      <Field label={t("fieldKey")} hint={t("fieldKeyHint")} required>
        {(id) => <Input id={id} maxLength={50} value={form.field_key} onChange={(e) => set({ field_key: e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, "_") })} />}
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label={t("group")}>
          {(id) => (
            <Select id={id} value={form.group_code} onChange={(e) => set({ group_code: e.target.value })}>
              {(["PERSONAL", "CONTACT", "EXTRA"] as const).map((g) => (
                <option key={g} value={g}>
                  {tp(`group.${g.toLowerCase()}` as "group.personal")}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("fieldType")}>
          {(id) => (
            <Select id={id} value={form.field_type} onChange={(e) => set({ field_type: e.target.value as FieldType })}>
              {TYPES.map((ft) => (
                <option key={ft} value={ft}>
                  {t(`type.${ft}`)}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
      {form.field_type === "SELECT" && (
        <Field label={t("options")} hint={t("optionsHint")} required>
          {(id) => <Textarea id={id} rows={3} value={form.options} onChange={(e) => set({ options: e.target.value })} />}
        </Field>
      )}
    </Modal>
  );
}
