"use client";

import { Pencil, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Alert, Button, Card, EmptyState, Field, Input, LoadingBlock, Modal, Select, StatusBadge, Table, Td } from "@/components/ui";
import { ImageUpload } from "@/components/ui/image-upload";
import { useApi, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { OrgItem, Status } from "@/lib/types";

export type OrgKind = "brands" | "departments" | "positions";

type FormState = { code: string; name: string; status: Status; parent_id: string; name_en: string; logo_path: string };

const emptyForm: FormState = { code: "", name: "", status: "ACTIVE", parent_id: "", name_en: "", logo_path: "" };

/** Sắp xếp phòng ban theo cây: cha trước, con thụt lề. */
function asTree(items: OrgItem[]): { item: OrgItem; depth: number }[] {
  const children = new Map<string | null, OrgItem[]>();
  const ids = new Set(items.map((i) => i.id));
  for (const item of items) {
    const parent = item.parent_id && ids.has(item.parent_id) ? item.parent_id : null;
    children.set(parent, [...(children.get(parent) ?? []), item]);
  }
  const out: { item: OrgItem; depth: number }[] = [];
  const walk = (parent: string | null, depth: number) => {
    for (const item of children.get(parent) ?? []) {
      out.push({ item, depth });
      walk(item.id, depth + 1);
    }
  };
  walk(null, 0);
  return out;
}

export function OrgPanel({ companyId, kind }: { companyId: string; kind: OrgKind }) {
  const t = useTranslations("Org");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const { data, loading, error, reload } = useApi<OrgItem[]>(`/companies/${companyId}/${kind}`);
  const [editing, setEditing] = useState<OrgItem | "new" | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const rows = useMemo(
    () => (kind === "departments" ? asTree(data ?? []) : (data ?? []).map((item) => ({ item, depth: 0 }))),
    [data, kind],
  );

  function open(item: OrgItem | "new") {
    setFormError(null);
    setEditing(item);
    setForm(
      item === "new"
        ? emptyForm
        : {
            code: item.code,
            name: item.name,
            status: item.status,
            parent_id: item.parent_id ?? "",
            name_en: item.name_en ?? "",
            logo_path: item.logo_path ?? "",
          },
    );
  }

  async function save() {
    setSaving(true);
    setFormError(null);
    const body: Record<string, unknown> = { code: form.code.trim(), name: form.name.trim() };
    if (kind === "departments") body.parent_id = form.parent_id || null;
    if (kind === "positions") body.name_en = form.name_en.trim() || null;
    if (kind === "brands") body.logo_path = form.logo_path.trim() || null;
    try {
      if (editing === "new") {
        await api(`/companies/${companyId}/${kind}`, { method: "POST", json: body });
      } else if (editing) {
        await api(`/companies/${companyId}/${kind}/${editing.id}`, { method: "PATCH", json: { ...body, status: form.status } });
      }
      setEditing(null);
      reload();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  const head = [t("code"), t("name")];
  if (kind === "positions") head.push(t("nameEn"));
  head.push(tc("status"), "");

  return (
    <Card
      title={t(`${kind}Title`)}
      actions={
        <Button size="sm" onClick={() => open("new")}>
          <Plus className="size-3.5" /> {t(`${kind}Add`)}
        </Button>
      }
    >
      {error ? (
        <Alert>{errorMessage(error)}</Alert>
      ) : loading ? (
        <LoadingBlock />
      ) : rows.length === 0 ? (
        <EmptyState>{tc("empty")}</EmptyState>
      ) : (
        <Table head={head}>
          {rows.map(({ item, depth }) => (
            <tr key={item.id} className={item.status === "INACTIVE" ? "text-slate-400" : ""}>
              <Td className="font-mono text-xs">{item.code}</Td>
              <Td>
                <span style={{ paddingLeft: depth * 16 }}>
                  {depth > 0 && <span className="mr-1 text-slate-300">└</span>}
                  {item.name}
                </span>
              </Td>
              {kind === "positions" && <Td>{item.name_en ?? "—"}</Td>}
              <Td>
                <StatusBadge value={item.status} />
              </Td>
              <Td className="text-right">
                <Button size="sm" variant="ghost" onClick={() => open(item)} aria-label={tc("edit")}>
                  <Pencil className="size-3.5" />
                </Button>
              </Td>
            </tr>
          ))}
        </Table>
      )}

      <Modal
        open={editing !== null}
        title={editing === "new" ? t(`${kind}Add`) : t(`${kind}Edit`)}
        onClose={() => setEditing(null)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>
              {tc("cancel")}
            </Button>
            <Button onClick={save} loading={saving} disabled={!form.code.trim() || !form.name.trim()}>
              {tc("save")}
            </Button>
          </>
        }
      >
        {formError && <Alert>{formError}</Alert>}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("code")} hint={t("codeHint")} required>
            {(id) => <Input id={id} value={form.code} maxLength={50} onChange={(e) => setForm({ ...form, code: e.target.value })} />}
          </Field>
          <Field label={t("name")} required>
            {(id) => <Input id={id} value={form.name} maxLength={255} onChange={(e) => setForm({ ...form, name: e.target.value })} />}
          </Field>
          {kind === "positions" && (
            <Field label={t("nameEn")}>
              {(id) => <Input id={id} value={form.name_en} onChange={(e) => setForm({ ...form, name_en: e.target.value })} />}
            </Field>
          )}
          {kind === "departments" && (
            <Field label={t("parent")}>
              {(id) => (
                <Select id={id} value={form.parent_id} onChange={(e) => setForm({ ...form, parent_id: e.target.value })}>
                  <option value="">{t("noParent")}</option>
                  {(data ?? [])
                    .filter((d) => editing === "new" || d.id !== editing?.id)
                    .map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                </Select>
              )}
            </Field>
          )}
          {kind === "brands" && (
            <div className="sm:col-span-2">
              <p className="mb-1 text-sm font-medium text-slate-700">{t("logo")}</p>
              <ImageUpload value={form.logo_path || null} onChange={(path) => setForm({ ...form, logo_path: path ?? "" })} />
            </div>
          )}
          {editing !== "new" && (
            <Field label={tc("status")}>
              {(id) => (
                <Select id={id} value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as Status })}>
                  <option value="ACTIVE">{tc("active")}</option>
                  <option value="INACTIVE">{tc("inactive")}</option>
                </Select>
              )}
            </Field>
          )}
        </div>
      </Modal>
    </Card>
  );
}
