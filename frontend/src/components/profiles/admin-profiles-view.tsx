"use client";

import { Plus, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Button, Card, EmptyState, Field, Input, LoadingBlock, Modal, PageHeader, Pagination, Select, Table, Td } from "@/components/ui";
import { Link, useRouter } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import type { Member, OrgItem, Page, ProfileStatus, ProfileSummary } from "@/lib/types";
import { ProfileStatusBadge, QrStatusBadge } from "./profile-detail";

const PAGE_SIZE = 20;

/** /profiles (Super Admin): hồ sơ của công ty đang chọn ở thanh trên cùng. */
export function AdminProfilesView() {
  const tn = useTranslations("Nav");
  const t = useTranslations("Profiles");
  const { company } = useAuth();
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader title={tn("profiles")} description={company?.name} />
      {company ? <ProfilesTable key={company.id} companyId={company.id} /> : <Alert tone="info">{t("pickCompany")}</Alert>}
    </div>
  );
}

function ProfilesTable({ companyId }: { companyId: string }) {
  const t = useTranslations("Profiles");
  const tc = useTranslations("Common");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<"" | ProfileStatus>("");
  const [dept, setDept] = useState("");
  const [creating, setCreating] = useState(false);
  const depts = useApi<OrgItem[]>(`/companies/${companyId}/departments`, { query: { status: "ACTIVE" } });
  const list = useApi<Page<ProfileSummary>>(
    "/profiles",
    { query: { page, page_size: PAGE_SIZE, q: search, status, department_id: dept } },
    [companyId, page, search, status, dept],
  );

  return (
    <Card
      actions={
        <Button onClick={() => setCreating(true)}>
          <Plus className="size-4" /> {t("createOnBehalf")}
        </Button>
      }
    >
      <form
        className="mb-4 flex flex-wrap gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setSearch(q);
        }}
      >
        <Input className="max-w-xs" placeholder={t("searchPlaceholder")} value={q} onChange={(e) => setQ(e.target.value)} />
        <Button type="submit" variant="secondary">
          <Search className="size-4" /> {tc("search")}
        </Button>
        <Select className="max-w-[12rem]" value={dept} onChange={(e) => (setDept(e.target.value), setPage(1))} aria-label={t("department")}>
          <option value="">{t("allDepartments")}</option>
          {(depts.data ?? []).map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </Select>
        <Select className="max-w-[12rem]" value={status} onChange={(e) => (setStatus(e.target.value as ProfileStatus), setPage(1))} aria-label={tc("status")}>
          <option value="">{tc("allStatuses")}</option>
          {(["ACTIVE", "LOCKED", "ARCHIVED"] as const).map((s) => (
            <option key={s} value={s}>
              {t(`status.${s}`)}
            </option>
          ))}
        </Select>
      </form>
      {!!list.error && <Alert>{errorMessage(list.error)}</Alert>}
      {!list.data ? (
        <LoadingBlock />
      ) : list.data.items.length === 0 ? (
        <EmptyState>{t("noProfiles")}</EmptyState>
      ) : (
        <>
          <Table head={[t("fullName"), t("department"), t("position"), t("profileStatus"), t("qr"), t("version"), t("updatedAt")]}>
            {list.data.items.map((p) => (
              <tr key={p.id} className="hover:bg-slate-50">
                <Td>
                  <Link href={`/profiles/${p.id}`} className="font-medium text-navy-800 hover:underline">
                    {p.full_name}
                  </Link>
                  <div className="text-xs text-slate-500">
                    {p.user_email}
                    {p.employee_code && ` · ${p.employee_code}`}
                  </div>
                </Td>
                <Td>{p.department_name ?? "—"}</Td>
                <Td>{p.position_name ?? "—"}</Td>
                <Td>
                  <ProfileStatusBadge status={p.status} />
                  {!p.is_public && <span className="ml-1 text-xs text-slate-500">({t("notPublic")})</span>}
                </Td>
                <Td>
                  <QrStatusBadge status={p.qr?.status} />
                </Td>
                <Td>v{p.version_number}</Td>
                <Td className="whitespace-nowrap text-slate-600">{fmt(p.updated_at)}</Td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onPage={setPage} />
        </>
      )}
      {creating && <CreateOnBehalfModal companyId={companyId} onClose={() => setCreating(false)} />}
    </Card>
  );
}

function CreateOnBehalfModal({ companyId, onClose }: { companyId: string; onClose: () => void }) {
  const t = useTranslations("Profiles");
  const tc = useTranslations("Common");
  const router = useRouter();
  const errorMessage = useErrorMessage();
  const members = useApi<Page<Member>>(`/companies/${companyId}/members`, { query: { page_size: 100 } });
  const [userId, setUserId] = useState("");
  const candidates = (members.data?.items ?? []).filter((m) => !m.has_profile && m.employment_status !== "TERMINATED");
  return (
    <Modal
      open
      title={t("createOnBehalf")}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {tc("cancel")}
          </Button>
          <Button disabled={!userId} onClick={() => router.push({ pathname: "/profiles/new", query: { company: companyId, user: userId } })}>
            {t("next")}
          </Button>
        </>
      }
    >
      {!!members.error && <Alert>{errorMessage(members.error)}</Alert>}
      {!members.data ? (
        <LoadingBlock />
      ) : candidates.length === 0 ? (
        <EmptyState>{t("everyoneHasProfile")}</EmptyState>
      ) : (
        <Field label={t("pickEmployee")}>
          {(id) => (
            <Select id={id} value={userId} onChange={(e) => setUserId(e.target.value)}>
              <option value="">—</option>
              {candidates.map((m) => (
                <option key={m.user_id} value={m.user_id}>
                  {m.full_name} ({m.email})
                </option>
              ))}
            </Select>
          )}
        </Field>
      )}
    </Modal>
  );
}
