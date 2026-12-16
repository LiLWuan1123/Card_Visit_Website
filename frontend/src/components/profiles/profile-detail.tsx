"use client";

import { Eye, GitCompare, History, Pencil, RotateCcw } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  Field,
  LoadingBlock,
  Modal,
  PageHeader,
  Pagination,
  Select,
  Table,
  Td,
} from "@/components/ui";
import { Link } from "@/i18n/navigation";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type {
  EffectiveField,
  Page,
  ProfileDetail,
  ProfileFieldsConfig,
  ProfileStatus,
  VersionCompare,
  VersionDetail,
  VersionSummary,
} from "@/lib/types";
import { QrPanel } from "@/components/qr/qr-panel";
import { ProfileCardPanel } from "@/components/templates/profile-card-panel";
import { FieldValueView, ProfileDataView, useFieldLabel } from "./fields";

const VERSIONS_PAGE = 10;

export function ProfileStatusBadge({ status }: { status: ProfileStatus }) {
  const t = useTranslations("Profiles");
  const tone = status === "ACTIVE" ? "green" : status === "LOCKED" ? "amber" : "slate";
  return <Badge tone={tone}>{t(`status.${status}`)}</Badge>;
}

export function QrStatusBadge({ status }: { status: string | undefined }) {
  const t = useTranslations("Profiles");
  if (!status) return <Badge>{t("qrNone")}</Badge>;
  return <Badge tone={status === "ACTIVE" ? "green" : status === "SUSPENDED" || status === "INACTIVE" ? "amber" : "red"}>{t(`qrStatus.${status}` as "qrStatus.ACTIVE")}</Badge>;
}

export function ProfileDetailView({ profileId, basePath, saved = false }: { profileId: string; basePath: "/my-cards" | "/profiles"; saved?: boolean }) {
  const t = useTranslations("Profiles");
  const errorMessage = useErrorMessage();
  const { isSuperAdmin } = useAuth();
  const profile = useApi<ProfileDetail>(`/profiles/${profileId}`, { noCompany: true });
  const config = useApi<ProfileFieldsConfig>(profile.data ? `/companies/${profile.data.company_id}/profile-fields` : null, { noCompany: true });
  const [versionsTick, setVersionsTick] = useState(0);

  if (profile.error) {
    return (
      <div className="mx-auto max-w-5xl space-y-6">
        <PageHeader title={t("detailTitle")} />
        <Alert>{errorMessage(profile.error)}</Alert>
      </div>
    );
  }
  const p = profile.data;
  if (!p) return <LoadingBlock />;
  // Nhân viên đã nghỉ việc không đọc được cấu hình công ty ⇒ hiển thị nhãn theo mã trường.
  const fields: EffectiveField[] = config.data?.fields ?? [];
  const onChanged = (next: ProfileDetail) => {
    profile.setData(next);
    setVersionsTick((n) => n + 1);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        title={p.full_name || t("detailTitle")}
        description={[p.company_name, p.position_name, p.department_name].filter(Boolean).join(" · ")}
        actions={
          p.can_edit && (
            <Link href={`${basePath}/${p.id}/edit`}>
              <Button>
                <Pencil className="size-4" /> {t("edit")}
              </Button>
            </Link>
          )
        }
      />
      {saved && <Alert tone="success">{t("savedLive")}</Alert>}
      {!p.can_edit && p.status !== "ARCHIVED" && !isSuperAdmin && <Alert tone="info">{t("readOnlyNotice")}</Alert>}

      <ProfileCardPanel profile={p} onChanged={onChanged} />

      <div className="grid gap-4 md:grid-cols-3">
        <Card className="md:col-span-2" title={t("currentContent", { n: p.current_version?.version_number ?? "—" })}>
          {p.current_version ? <ProfileDataView data={p.current_version.data} fields={fields} /> : <EmptyState>{t("noVersion")}</EmptyState>}
        </Card>
        <div className="space-y-4">
          <Card title={t("summary")}>
            <dl className="space-y-2 text-sm">
              <Row label={t("profileStatus")}>
                <ProfileStatusBadge status={p.status} />
              </Row>
              <Row label={t("public")}>{p.is_public ? <Badge tone="green">{t("yes")}</Badge> : <Badge>{t("no")}</Badge>}</Row>
              <Row label={t("employeeCanEdit")}>{p.employee_can_edit ? t("yes") : t("no")}</Row>
              {p.public_mode === "LEFT_COMPANY" && (
                <Row label={t("publicMode")}>
                  <Badge tone="amber">{t("leftCompanyMode")}</Badge>
                </Row>
              )}
              <Row label={t("qr")}>
                <QrStatusBadge status={p.qr?.status} />
              </Row>
              <Row label={t("owner")}>{p.user_email}</Row>
            </dl>
          </Card>
          <QrPanel profileId={p.id} fileName={`qr-${p.employee_code || p.full_name || p.id}`} onChanged={profile.reload} />
          {isSuperAdmin && <AdminControls profile={p} brands={config.data?.brands ?? []} onChanged={onChanged} />}
        </div>
      </div>

      <VersionsCard key={versionsTick} profile={p} fields={fields} onRestored={onChanged} />
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-right text-slate-900">{children}</dd>
    </div>
  );
}

function AdminControls({ profile, brands, onChanged }: { profile: ProfileDetail; brands: { id: string; name: string }[]; onChanged: (p: ProfileDetail) => void }) {
  const t = useTranslations("Profiles");
  const errorMessage = useErrorMessage();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(path: string, json: unknown) {
    setBusy(true);
    setError(null);
    try {
      onChanged(await api<ProfileDetail>(`/profiles/${profile.id}/${path}`, { method: "PATCH", json, noCompany: true }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title={t("adminControls")}>
      <div className="space-y-3 text-sm">
        {error && <Alert>{error}</Alert>}
        <label className="flex items-center justify-between gap-2">
          <span>{t("public")}</span>
          <input type="checkbox" className="size-4 accent-navy-700" disabled={busy} checked={profile.is_public} onChange={(e) => run("settings", { is_public: e.target.checked })} />
        </label>
        <label className="flex items-center justify-between gap-2">
          <span>{t("employeeCanEdit")}</span>
          <input type="checkbox" className="size-4 accent-navy-700" disabled={busy} checked={profile.employee_can_edit} onChange={(e) => run("settings", { employee_can_edit: e.target.checked })} />
        </label>
        {brands.length > 0 && (
          <Field label={t("brand")}>
            {(id) => (
              <Select id={id} disabled={busy} value={profile.brand_id ?? ""} onChange={(e) => run("settings", { brand_id: e.target.value || null })}>
                <option value="">{t("noBrand")}</option>
                {brands.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        )}
        <Field label={t("profileStatus")}>
          {(id) => (
            <Select id={id} disabled={busy} value={profile.status} onChange={(e) => run("status", { status: e.target.value })}>
              {(["ACTIVE", "LOCKED", "ARCHIVED"] as const).map((s) => (
                <option key={s} value={s}>
                  {t(`status.${s}`)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <p className="text-xs text-slate-500">{t("statusHelp")}</p>
      </div>
    </Card>
  );
}

function VersionsCard({ profile, fields, onRestored }: { profile: ProfileDetail; fields: EffectiveField[]; onRestored: (p: ProfileDetail) => void }) {
  const t = useTranslations("Profiles");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const [page, setPage] = useState(1);
  const list = useApi<Page<VersionSummary>>(`/profiles/${profile.id}/versions`, { noCompany: true, query: { page, page_size: VERSIONS_PAGE } }, [page]);
  const [viewing, setViewing] = useState<VersionSummary | null>(null);
  const [comparing, setComparing] = useState<VersionSummary | null>(null);
  const [restoring, setRestoring] = useState<VersionSummary | null>(null);
  const [restoreError, setRestoreError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function restore() {
    if (!restoring) return;
    setBusy(true);
    setRestoreError(null);
    try {
      const next = await api<ProfileDetail>(`/profiles/${profile.id}/versions/${restoring.id}/restore`, {
        method: "POST",
        noCompany: true,
        json: { lock_version: profile.lock_version },
      });
      setRestoring(null);
      onRestored(next);
    } catch (err) {
      setRestoreError(err instanceof ApiError && err.code === "PROFILE_VERSION_CONFLICT" ? t("conflict") : errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card
      title={
        <span className="flex items-center gap-2">
          <History className="size-4" /> {t("versionsTitle")}
        </span>
      }
    >
      {!!list.error && <Alert>{errorMessage(list.error)}</Alert>}
      {!list.data ? (
        <LoadingBlock />
      ) : list.data.items.length === 0 ? (
        <EmptyState>{t("noVersion")}</EmptyState>
      ) : (
        <>
          <Table head={[t("version"), t("sourceHeader"), t("changeNote"), t("by"), t("at"), ""]}>
            {list.data.items.map((v) => (
              <tr key={v.id}>
                <Td className="whitespace-nowrap">
                  <span className="font-medium">v{v.version_number}</span> {v.is_current && <Badge tone="gold">{t("current")}</Badge>}
                </Td>
                <Td className="whitespace-nowrap">
                  {t(`source.${v.source}`)}
                  {v.restored_from_number && <span className="text-slate-500"> (v{v.restored_from_number})</span>}
                </Td>
                <Td className="max-w-xs truncate text-slate-600">{v.change_note || "—"}</Td>
                <Td className="text-slate-600">{v.created_by_name || t("system")}</Td>
                <Td className="whitespace-nowrap text-slate-600">{fmt(v.created_at)}</Td>
                <Td className="whitespace-nowrap text-right">
                  <Button size="sm" variant="ghost" onClick={() => setViewing(v)} aria-label={t("view")}>
                    <Eye className="size-3.5" /> {t("view")}
                  </Button>
                  {!v.is_current && (
                    <Button size="sm" variant="ghost" onClick={() => setComparing(v)}>
                      <GitCompare className="size-3.5" /> {t("compare")}
                    </Button>
                  )}
                  {!v.is_current && profile.can_edit && (
                    <Button size="sm" variant="ghost" onClick={() => setRestoring(v)}>
                      <RotateCcw className="size-3.5" /> {t("restore")}
                    </Button>
                  )}
                </Td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={VERSIONS_PAGE} total={list.data.total} onPage={setPage} />
        </>
      )}

      {viewing && <VersionModal profileId={profile.id} version={viewing} fields={fields} onClose={() => setViewing(null)} />}
      {comparing && profile.current_version && (
        <CompareModal profileId={profile.id} from={comparing} toId={profile.current_version.id} fields={fields} onClose={() => setComparing(null)} />
      )}
      <ConfirmDialog
        open={!!restoring}
        title={t("restoreTitle", { n: restoring?.version_number ?? 0 })}
        message={
          <div className="space-y-2">
            <p>{t("restoreConfirm", { n: restoring?.version_number ?? 0 })}</p>
            {restoreError && <Alert>{restoreError}</Alert>}
          </div>
        }
        confirmLabel={t("restore")}
        loading={busy}
        onConfirm={restore}
        onClose={() => {
          setRestoring(null);
          setRestoreError(null);
        }}
      />
    </Card>
  );
}

function VersionModal({ profileId, version, fields, onClose }: { profileId: string; version: VersionSummary; fields: EffectiveField[]; onClose: () => void }) {
  const t = useTranslations("Profiles");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const detail = useApi<VersionDetail>(`/profiles/${profileId}/versions/${version.id}`, { noCompany: true });
  return (
    <Modal open size="lg" title={`${t("version")} v${version.version_number} · ${fmt(version.created_at)}`} onClose={onClose}>
      {!!detail.error && <Alert>{errorMessage(detail.error)}</Alert>}
      {detail.data ? <ProfileDataView data={detail.data.data} fields={fields} /> : <LoadingBlock />}
    </Modal>
  );
}

function CompareModal({ profileId, from, toId, fields, onClose }: { profileId: string; from: VersionSummary; toId: string; fields: EffectiveField[]; onClose: () => void }) {
  const t = useTranslations("Profiles");
  const label = useFieldLabel();
  const errorMessage = useErrorMessage();
  const byKey = new Map(fields.map((f) => [f.field_key, f]));
  const cmp = useApi<VersionCompare>(`/profiles/${profileId}/versions/compare`, { noCompany: true, query: { from: from.id, to: toId } });
  const show = (group: string, key: string, value: unknown) => {
    if (group === "visibility") {
      const v = value as { card?: boolean; public?: boolean } | null;
      return v ? `${t("onCard")}: ${v.card ? "✓" : "✗"} · ${t("onPublic")}: ${v.public ? "✓" : "✗"}` : "—";
    }
    return <FieldValueView field={byKey.get(key)} value={value} />;
  };
  return (
    <Modal open size="lg" title={t("compareTitle", { from: from.version_number, to: cmp.data?.to_version.version_number ?? "…" })} onClose={onClose}>
      {!!cmp.error && <Alert>{errorMessage(cmp.error)}</Alert>}
      {!cmp.data ? (
        <LoadingBlock />
      ) : cmp.data.changes.length === 0 ? (
        <EmptyState>{t("noDifferences")}</EmptyState>
      ) : (
        <Table head={[t("field"), `v${cmp.data.from_version.version_number}`, `v${cmp.data.to_version.version_number}`]}>
          {cmp.data.changes.map((c) => (
            <tr key={`${c.group}.${c.field_key}`}>
              <Td className="text-slate-600">
                {label(byKey.get(c.field_key), c.field_key)}
                {c.group === "visibility" && <span className="block text-xs text-slate-400">{t("visibilityLabel")}</span>}
              </Td>
              <Td className="bg-red-50/60">{show(c.group, c.field_key, c.old)}</Td>
              <Td className="bg-emerald-50/60">{show(c.group, c.field_key, c.new)}</Td>
            </tr>
          ))}
        </Table>
      )}
    </Modal>
  );
}
