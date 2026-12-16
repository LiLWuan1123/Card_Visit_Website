"use client";

import { ExternalLink, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { QrStatusBadge } from "@/components/profiles/profile-detail";
import { Alert, Badge, Button, Card, EmptyState, Input, LoadingBlock, PageHeader, Pagination, Select, Table, Td } from "@/components/ui";
import { Link } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import type { Page, QrListItem, QrStatus } from "@/lib/types";

const PAGE_SIZE = 20;
const STATUSES: QrStatus[] = ["ACTIVE", "INACTIVE", "SUSPENDED", "EXPIRED", "REVOKED"];

/** /qr-management (Super Admin): QR của công ty đang chọn. */
export function QrListView() {
  const t = useTranslations("Qr");
  const { company } = useAuth();
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader title={t("title")} description={company?.name} />
      {company ? <QrTable key={company.id} companyId={company.id} /> : <Alert tone="info">{t("pickCompany")}</Alert>}
    </div>
  );
}

function QrTable({ companyId }: { companyId: string }) {
  const t = useTranslations("Qr");
  const tc = useTranslations("Common");
  const ts = useTranslations("Profiles");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<"" | QrStatus>("");
  const [history, setHistory] = useState(false);
  const list = useApi<Page<QrListItem>>(
    "/qr",
    { query: { page, page_size: PAGE_SIZE, q: search, status, include_history: history || undefined } },
    [companyId, page, search, status, history],
  );

  return (
    <Card>
      <form
        className="mb-4 flex flex-wrap items-center gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setSearch(q.trim());
        }}
      >
        <Input className="max-w-xs" placeholder={t("searchPlaceholder")} value={q} onChange={(e) => setQ(e.target.value)} />
        <Button type="submit" variant="secondary">
          <Search className="size-4" /> {tc("search")}
        </Button>
        <Select className="max-w-[12rem]" value={status} onChange={(e) => (setStatus(e.target.value as QrStatus), setPage(1))} aria-label={t("status")}>
          <option value="">{t("allStatuses")}</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {ts(`qrStatus.${s}`)}
            </option>
          ))}
        </Select>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input type="checkbox" className="size-4 accent-navy-700" checked={history} onChange={(e) => (setHistory(e.target.checked), setPage(1))} />
          {t("includeHistory")}
        </label>
      </form>
      {!!list.error && <Alert>{errorMessage(list.error)}</Alert>}
      {!list.data ? (
        <LoadingBlock />
      ) : list.data.items.length === 0 ? (
        <EmptyState>{t("noQr")}</EmptyState>
      ) : (
        <>
          <Table head={[t("employee"), t("token"), t("status"), t("expiresAt"), t("scans"), t("lastScan"), ""]}>
            {list.data.items.map((i) => (
              <tr key={i.id} className="hover:bg-slate-50">
                <Td>
                  <Link href={`/profiles/${i.profile_id}`} className="font-medium text-navy-800 hover:underline">
                    {i.full_name}
                  </Link>
                  <div className="text-xs text-slate-500">
                    {[i.employee_code, i.department_name].filter(Boolean).join(" · ") || i.user_email}
                  </div>
                  {i.employment_status === "TERMINATED" && (
                    <span className="mr-1">
                      <Badge tone="red">{t("employmentLeft")}</Badge>
                    </span>
                  )}
                  {i.public_mode === "LEFT_COMPANY" && <Badge tone="amber">{t("leftNotice")}</Badge>}
                </Td>
                <Td className="font-mono text-xs text-slate-600">…{i.token.slice(-8)}</Td>
                <Td>
                  <QrStatusBadge status={i.status} />
                  {i.status_reason && <div className="mt-0.5 max-w-[12rem] truncate text-xs text-slate-500">{i.status_reason}</div>}
                </Td>
                <Td className="whitespace-nowrap text-slate-600">{i.expires_at ? fmt(i.expires_at) : "—"}</Td>
                <Td className="text-right tabular-nums">{i.scan_count}</Td>
                <Td className="whitespace-nowrap text-slate-600">{fmt(i.last_scanned_at)}</Td>
                <Td className="text-right">
                  <a href={`/card/${i.token}`} target="_blank" rel="noreferrer" aria-label={t("openPublic")} className="inline-flex rounded p-1 text-navy-700 hover:bg-navy-50">
                    <ExternalLink className="size-4" />
                  </a>
                </Td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onPage={setPage} />
        </>
      )}
    </Card>
  );
}
