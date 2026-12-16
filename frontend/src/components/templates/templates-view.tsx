"use client";

import { Plus, Star } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Badge, Button, Card, EmptyState, Field, Input, LoadingBlock, Modal, PageHeader, Select, Table, Td } from "@/components/ui";
import { Link, useRouter } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { AvailableTemplate, CardTemplate, CardTemplateDetail, TemplateScope, TemplateStatus } from "@/lib/types";
import { CardFrame, PreviewPlaceholder, usePreview } from "./card-preview";

export function TemplateStatusBadge({ status }: { status: TemplateStatus }) {
  const t = useTranslations("Templates");
  return <Badge tone={status === "ACTIVE" ? "green" : status === "DRAFT" ? "amber" : "slate"}>{t(`status.${status}`)}</Badge>;
}

/** /templates (Super Admin): thư viện mẫu (chung + riêng công ty) và mẫu mặc định của công ty đang chọn. */
export function TemplatesView() {
  const t = useTranslations("Templates");
  const errorMessage = useErrorMessage();
  const fmt = useDateTime();
  const { company } = useAuth();
  const list = useApi<CardTemplate[]>("/templates", { noCompany: true });
  const [creating, setCreating] = useState(false);
  const thumbs = usePreview(
    list.data
      ? { template_version_ids: list.data.filter((x) => x.current_version).map((x) => x.current_version!.id).slice(0, 20) }
      : null,
  );
  const thumbOf = (x: CardTemplate) => thumbs.data?.items.find((i) => i.template_version_id === x.current_version?.id);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          <Button onClick={() => setCreating(true)}>
            <Plus className="size-4" /> {t("create")}
          </Button>
        }
      />
      {company && <CompanyTemplates key={company.id} companyId={company.id} companyName={company.name} onChanged={list.reload} />}

      <Card title={t("library")}>
        {!!list.error && <Alert>{errorMessage(list.error)}</Alert>}
        {!list.data ? (
          <LoadingBlock />
        ) : list.data.length === 0 ? (
          <EmptyState>{t("empty")}</EmptyState>
        ) : (
          <Table head={[t("preview"), t("name"), t("scope"), t("statusLabel"), t("version"), t("profiles"), t("updated")]}>
            {list.data.map((x) => {
              const thumb = thumbOf(x);
              return (
                <tr key={x.id} className="hover:bg-slate-50">
                  <Td className="w-40">
                    {x.current_version ? thumb ? <CardFrame html={thumb.front_html} title={x.name} className="shadow-none" /> : <PreviewPlaceholder /> : <span className="text-xs text-slate-400">—</span>}
                  </Td>
                  <Td>
                    <Link href={`/templates/${x.id}`} className="font-medium text-navy-800 hover:underline">
                      {x.name}
                    </Link>
                    <div className="font-mono text-xs text-slate-500">{x.code}</div>
                  </Td>
                  <Td className="whitespace-nowrap">
                    {x.scope === "SYSTEM" ? (
                      <span>
                        <Badge tone="navy">{t("scope_SYSTEM")}</Badge>
                        {!x.available_to_all && <div className="mt-1 text-xs text-slate-500">{t("grantedCount", { n: x.granted_company_ids.length })}</div>}
                      </span>
                    ) : (
                      <span>
                        <Badge tone="gold">{t("scope_COMPANY")}</Badge>
                        <div className="mt-1 text-xs text-slate-500">{x.company_name}</div>
                      </span>
                    )}
                  </Td>
                  <Td className="whitespace-nowrap">
                    <TemplateStatusBadge status={x.status} />
                  </Td>
                  <Td className="whitespace-nowrap">
                    {x.current_version ? `v${x.current_version.version_number}` : "—"}
                    {x.draft_version && (
                      <span className="ml-1">
                        <Badge tone="amber">{t("draftN", { n: x.draft_version.version_number })}</Badge>
                      </span>
                    )}
                  </Td>
                  <Td className="text-right tabular-nums">{x.profile_count}</Td>
                  <Td className="whitespace-nowrap text-slate-600">{fmt(x.updated_at)}</Td>
                </tr>
              );
            })}
          </Table>
        )}
      </Card>
      <CreateTemplateModal open={creating} templates={list.data ?? []} onClose={() => setCreating(false)} />
    </div>
  );
}

function CompanyTemplates({ companyId, companyName, onChanged }: { companyId: string; companyName: string; onChanged: () => void }) {
  const t = useTranslations("Templates");
  const errorMessage = useErrorMessage();
  const list = useApi<AvailableTemplate[]>(`/companies/${companyId}/templates`, { noCompany: true });
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function setDefault(templateId: string) {
    setBusy(templateId);
    setError(null);
    try {
      list.setData(await api<AvailableTemplate[]>(`/companies/${companyId}/default-template`, { method: "PUT", noCompany: true, json: { template_id: templateId } }));
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card title={t("companyTemplates", { company: companyName })}>
      <p className="mb-3 text-sm text-slate-600">{t("companyTemplatesHelp")}</p>
      {error && <Alert>{error}</Alert>}
      {!!list.error && <Alert>{errorMessage(list.error)}</Alert>}
      {!list.data ? (
        <LoadingBlock />
      ) : list.data.length === 0 ? (
        <Alert tone="warning">{t("noneAvailable")}</Alert>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {list.data.map((x) => (
            <li key={x.template_id} className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${x.is_default ? "border-navy-700 bg-navy-50" : "border-slate-200"}`}>
              <span className="font-medium text-slate-900">{x.name}</span>
              <span className="text-xs text-slate-500">v{x.version_number}</span>
              {x.is_default ? (
                <Badge tone="navy">
                  <Star className="mr-1 size-3" /> {t("default")}
                </Badge>
              ) : (
                <Button size="sm" variant="ghost" loading={busy === x.template_id} onClick={() => setDefault(x.template_id)}>
                  {t("setDefault")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function CreateTemplateModal({ open, templates, onClose }: { open: boolean; templates: CardTemplate[]; onClose: () => void }) {
  const t = useTranslations("Templates");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const router = useRouter();
  const { companies, company } = useAuth();
  const [scope, setScope] = useState<TemplateScope>("SYSTEM");
  const [companyId, setCompanyId] = useState(company?.id ?? "");
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [base, setBase] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const created = await api<CardTemplateDetail>("/templates", {
        method: "POST",
        noCompany: true,
        json: {
          scope,
          company_id: scope === "COMPANY" ? companyId || null : null,
          code,
          name,
          description: description || null,
          base_template_id: base || null,
        },
      });
      router.push(`/templates/${created.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      title={t("create")}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {tc("cancel")}
          </Button>
          <Button loading={busy} disabled={!code.trim() || !name.trim() || (scope === "COMPANY" && !companyId)} onClick={submit}>
            {t("create")}
          </Button>
        </>
      }
    >
      {error && <Alert>{error}</Alert>}
      <Field label={t("scope")}>
        {(id) => (
          <Select id={id} value={scope} onChange={(e) => setScope(e.target.value as TemplateScope)}>
            <option value="SYSTEM">{t("scope_SYSTEM")}</option>
            <option value="COMPANY">{t("scope_COMPANY")}</option>
          </Select>
        )}
      </Field>
      {scope === "COMPANY" && (
        <Field label={t("company")} required>
          {(id) => (
            <Select id={id} value={companyId} onChange={(e) => setCompanyId(e.target.value)}>
              <option value="">—</option>
              {companies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("code")} required hint={t("codeHint")}>
          {(id) => <Input id={id} maxLength={50} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} />}
        </Field>
        <Field label={t("name")} required>
          {(id) => <Input id={id} maxLength={255} value={name} onChange={(e) => setName(e.target.value)} />}
        </Field>
      </div>
      <Field label={t("descriptionLabel")}>
        {(id) => <Input id={id} maxLength={500} value={description} onChange={(e) => setDescription(e.target.value)} />}
      </Field>
      <Field label={t("baseTemplate")} hint={t("baseTemplateHint")}>
        {(id) => (
          <Select id={id} value={base} onChange={(e) => setBase(e.target.value)}>
            <option value="">{t("blankTemplate")}</option>
            {templates.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
          </Select>
        )}
      </Field>
    </Modal>
  );
}
