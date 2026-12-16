"use client";

import { ArrowLeft } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { MembersPanel } from "@/components/members/members-panel";
import { OrgPanel } from "@/components/org/org-panel";
import { Alert, Button, Card, ConfirmDialog, LoadingBlock, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { Link } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useApi, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { Company } from "@/lib/types";
import { CompanyForm, companyToForm, formToPayload } from "./company-form";

type Tab = "info" | "members" | "departments" | "positions" | "brands";

export function CompanyDetailView({ companyId }: { companyId: string }) {
  const t = useTranslations("Companies");
  const errorMessage = useErrorMessage();
  const auth = useAuth();
  const { data: company, error, loading, setData } = useApi<Company>(`/companies/${companyId}`, { noCompany: true });
  const [tab, setTab] = useState<Tab>("info");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [confirmStatus, setConfirmStatus] = useState(false);

  if (error) return <Alert>{errorMessage(error)}</Alert>;
  if (loading || !company) return <LoadingBlock />;

  async function toggleStatus() {
    if (!company) return;
    setSaving(true);
    try {
      const updated = await api<Company>(`/companies/${companyId}/status`, {
        method: "PATCH",
        noCompany: true,
        json: { status: company.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" },
      });
      setData(updated);
      setConfirmStatus(false);
    } catch (err) {
      setSaveError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <Link href="/companies" className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-navy-700">
        <ArrowLeft className="size-4" /> {t("backToList")}
      </Link>
      <PageHeader
        title={
          <span className="flex items-center gap-3">
            {company.name} <StatusBadge value={company.status} />
          </span>
        }
        description={<span className="font-mono">{company.code}</span>}
        actions={
          <Button variant={company.status === "ACTIVE" ? "danger" : "secondary"} onClick={() => setConfirmStatus(true)}>
            {company.status === "ACTIVE" ? t("deactivate") : t("activate")}
          </Button>
        }
      />
      <Tabs<Tab>
        value={tab}
        onChange={setTab}
        tabs={[
          { key: "info", label: t("tabInfo") },
          { key: "members", label: t("tabMembers") },
          { key: "departments", label: t("tabDepartments") },
          { key: "positions", label: t("tabPositions") },
          { key: "brands", label: t("tabBrands") },
        ]}
      />
      {saveError && <Alert>{saveError}</Alert>}
      {tab === "info" && (
        <CompanyInfoCard
          key={company.updated_at}
          company={company}
          onSaved={async (updated) => {
            setData(updated);
            await auth.reload();
          }}
        />
      )}
      {tab === "members" && <MembersPanel companyId={companyId} />}
      {tab === "departments" && <OrgPanel companyId={companyId} kind="departments" />}
      {tab === "positions" && <OrgPanel companyId={companyId} kind="positions" />}
      {tab === "brands" && <OrgPanel companyId={companyId} kind="brands" />}

      <ConfirmDialog
        open={confirmStatus}
        title={company.status === "ACTIVE" ? t("deactivate") : t("activate")}
        message={company.status === "ACTIVE" ? t("deactivateConfirm") : t("activateConfirm")}
        confirmLabel={company.status === "ACTIVE" ? t("deactivate") : t("activate")}
        danger={company.status === "ACTIVE"}
        loading={saving}
        onConfirm={toggleStatus}
        onClose={() => setConfirmStatus(false)}
      />
    </div>
  );
}

function CompanyInfoCard({ company, onSaved }: { company: Company; onSaved: (c: Company) => Promise<void> }) {
  const t = useTranslations("Companies");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const [form, setForm] = useState(() => companyToForm(company));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function save() {
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const updated = await api<Company>(`/companies/${company.id}`, {
        method: "PATCH",
        noCompany: true,
        json: formToPayload(form, company),
      });
      setSaved(true);
      await onSaved(updated);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card
      title={t("tabInfo")}
      actions={
        <Button onClick={save} loading={saving} disabled={!form.code.trim() || !form.name.trim()}>
          {tc("save")}
        </Button>
      }
    >
      <div className="space-y-4">
        {error && <Alert>{error}</Alert>}
        {saved && <Alert tone="success">{tc("saved")}</Alert>}
        <Alert tone="info">{t("syncNotice")}</Alert>
        <CompanyForm value={form} onChange={setForm} />
      </div>
    </Card>
  );
}
