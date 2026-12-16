"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Card, EmptyState, LoadingBlock, PageHeader, Select, Table, Td } from "@/components/ui";
import { Link } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useApi, useErrorMessage } from "@/lib/hooks";
import type { ReportOverview } from "@/lib/types";

const OUTCOMES = [
  { key: "shown", api: "SHOWN", color: "bg-emerald-600" },
  { key: "left_notice", api: "LEFT_NOTICE", color: "bg-amber-500" },
  { key: "blocked", api: "BLOCKED", color: "bg-red-600" },
] as const;

/** /reports (Super Admin): báo cáo tổng hợp toàn hệ thống hoặc công ty đang chọn. */
export function ReportsView() {
  const t = useTranslations("Reports");
  const errorMessage = useErrorMessage();
  const { company } = useAuth();
  const [scope, setScope] = useState<"all" | "company">("all");
  const [days, setDays] = useState(30);
  const companyId = scope === "company" ? company?.id : undefined;
  const res = useApi<ReportOverview>("/reports/overview", { noCompany: true, query: { company_id: companyId, days } }, [companyId, days]);
  const r = res.data;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        title={t("title")}
        description={r ? t("period", { from: r.start_date, to: r.end_date }) : undefined}
        actions={
          <div className="flex flex-wrap gap-2">
            <Select className="w-auto" value={scope} onChange={(e) => setScope(e.target.value as "all" | "company")} aria-label={t("scope")}>
              <option value="all">{t("allCompanies")}</option>
              {company && <option value="company">{company.name}</option>}
            </Select>
            <Select className="w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label={t("days")}>
              {[7, 30, 90, 365].map((d) => (
                <option key={d} value={d}>
                  {t("lastDays", { n: d })}
                </option>
              ))}
            </Select>
          </div>
        }
      />
      {!!res.error && <Alert>{errorMessage(res.error)}</Alert>}
      {!r ? (
        <LoadingBlock />
      ) : (
        <div className={`space-y-6 ${res.loading ? "opacity-60" : ""}`}>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label={t("profiles")} value={r.profiles_total} sub={t("profilesActive", { n: r.profiles_by_status.ACTIVE ?? 0 })} />
            <Stat label={t("qrActive")} value={r.qr_by_status.ACTIVE ?? 0} sub={t("qrOther", { n: Object.entries(r.qr_by_status).filter(([k]) => k !== "ACTIVE").reduce((a, [, v]) => a + v, 0) })} />
            <Stat label={t("scans")} value={r.scans_total} sub={t("uniqueIps", { n: r.scans_unique_ips })} />
            <Stat label={t("cardsPrinted")} value={r.exports.cards_printed} sub={t("exportsN", { n: r.exports.exports, failed: r.exports.failed })} />
          </div>

          <Card title={t("scansByDay")}>
            <ScanChart rows={r.scans_by_day} />
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card title={t("statusBreakdown")}>
              <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
                <dt className="col-span-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{t("profiles")}</dt>
                {Object.entries(r.profiles_by_status).map(([k, v]) => (
                  <Pair key={`p-${k}`} label={t(`profileStatus.${k}` as "profileStatus.ACTIVE")} value={v} />
                ))}
                <dt className="col-span-2 mt-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{t("qrLatest")}</dt>
                {Object.entries(r.qr_by_status).map(([k, v]) => (
                  <Pair key={`q-${k}`} label={t(`qrStatus.${k}` as "qrStatus.ACTIVE")} value={v} />
                ))}
              </dl>
            </Card>
            <Card title={t("templateUsage")}>
              {r.template_usage.length === 0 ? (
                <EmptyState>{t("noData")}</EmptyState>
              ) : (
                <ul className="space-y-2 text-sm">
                  {r.template_usage.map((u) => {
                    const max = Math.max(...r.template_usage.map((x) => x.profiles), 1);
                    return (
                      <li key={u.template_id ?? "none"}>
                        <div className="flex justify-between">
                          <span>{u.name || t("companyDefault")}</span>
                          <span className="tabular-nums text-slate-600">{u.profiles}</span>
                        </div>
                        <div className="mt-1 h-2 rounded bg-slate-100">
                          <div className="h-2 rounded bg-navy-700" style={{ width: `${(u.profiles / max) * 100}%` }} />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </Card>
          </div>

          <Card title={t("topProfiles")}>
            {r.top_profiles.length === 0 ? (
              <EmptyState>{t("noScans")}</EmptyState>
            ) : (
              <Table head={[t("employee"), t("company"), t("scans")]}>
                {r.top_profiles.map((p) => (
                  <tr key={p.profile_id}>
                    <Td>
                      <Link href={`/profiles/${p.profile_id}`} className="font-medium text-navy-800 hover:underline">
                        {p.full_name}
                      </Link>
                    </Td>
                    <Td className="text-slate-600">{p.company_name}</Td>
                    <Td className="text-right tabular-nums">{p.scans}</Td>
                  </tr>
                ))}
              </Table>
            )}
          </Card>

          <Card title={t("byCompany")}>
            <Table head={[t("company"), t("members"), t("profiles"), t("qrActive"), t("scans"), t("cardsPrinted")]}>
              {r.companies.map((c) => (
                <tr key={c.company_id}>
                  <Td className="font-medium text-slate-900">{c.name}</Td>
                  <Td className="text-right tabular-nums">{c.members_active}</Td>
                  <Td className="text-right tabular-nums">{c.profiles}</Td>
                  <Td className="text-right tabular-nums">{c.qr_active}</Td>
                  <Td className="text-right tabular-nums">{c.scans}</Td>
                  <Td className="text-right tabular-nums">{c.cards_printed}</Td>
                </tr>
              ))}
            </Table>
          </Card>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value, sub }: { label: string; value: number; sub?: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="text-sm text-slate-500">{label}</div>
      <div className="mt-1 text-3xl font-semibold tabular-nums text-navy-800">{value.toLocaleString()}</div>
      {sub && <div className="mt-1 text-xs text-slate-500">{sub}</div>}
    </div>
  );
}

function Pair({ label, value }: { label: string; value: number }) {
  return (
    <>
      <dt className="text-slate-600">{label}</dt>
      <dd className="text-right tabular-nums text-slate-900">{value}</dd>
    </>
  );
}

/** Cột chồng lượt quét theo ngày (hiển thị / thông báo nghỉ việc / bị chặn); di chuột xem số liệu. */
function ScanChart({ rows }: { rows: ReportOverview["scans_by_day"] }) {
  const t = useTranslations("Reports");
  const [hover, setHover] = useState<number | null>(null);
  const totals = rows.map((r) => r.shown + r.left_notice + r.blocked);
  const max = Math.max(...totals, 1);
  if (totals.every((n) => n === 0)) return <EmptyState>{t("noScans")}</EmptyState>;
  const h = hover !== null ? rows[hover] : null;
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-600">
        <div className="flex flex-wrap gap-4">
          {OUTCOMES.map((o) => (
            <span key={o.key} className="flex items-center gap-1.5">
              <span className={`inline-block size-2.5 rounded-sm ${o.color}`} /> {t(`outcome.${o.api}`)}
            </span>
          ))}
        </div>
        <div className="min-h-4 tabular-nums" aria-live="polite">
          {h && `${h.date}: ${t("outcome.SHOWN")} ${h.shown} · ${t("outcome.LEFT_NOTICE")} ${h.left_notice} · ${t("outcome.BLOCKED")} ${h.blocked}`}
        </div>
      </div>
      <div className="flex h-44 items-end gap-px border-b border-slate-200" onMouseLeave={() => setHover(null)}>
        {rows.map((r, i) => (
          <div
            key={r.date}
            className={`flex h-full min-w-0 flex-1 flex-col justify-end ${hover === i ? "bg-slate-100" : ""}`}
            onMouseEnter={() => setHover(i)}
            title={`${r.date}: ${totals[i]}`}
          >
            {OUTCOMES.map((o) =>
              r[o.key] > 0 ? <div key={o.key} className={`${o.color} border-t-2 border-white first:rounded-t-sm`} style={{ height: `${(r[o.key] / max) * 100}%` }} /> : null,
            )}
          </div>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-xs text-slate-500">
        <span>{rows[0]?.date}</span>
        <span>{t("max", { n: max })}</span>
        <span>{rows[rows.length - 1]?.date}</span>
      </div>
    </div>
  );
}
