"use client";

import { Building2, CheckCircle2, CircleDashed, IdCard, Loader2, UserCog, Users, XCircle } from "lucide-react";
import { useTranslations } from "next-intl";
import { Card, LoadingBlock, PageHeader } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";
import type { HealthResponse } from "@/lib/api";
import type { DashboardData } from "@/lib/types";

const CURRENT_PHASE = 3;

function Stat({ icon: Icon, label, value, sub }: { icon: typeof Users; label: string; value: number | string; sub?: string }) {
  return (
    <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <span className="inline-flex size-11 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
        <Icon className="size-5" aria-hidden />
      </span>
      <div>
        <p className="text-2xl font-semibold text-navy-800">{value}</p>
        <p className="text-sm text-slate-600">{label}</p>
        {sub && <p className="text-xs text-slate-500">{sub}</p>}
      </div>
    </div>
  );
}

function StatusRow({ label, ok, extra }: { label: string; ok: boolean; extra?: string }) {
  return (
    <div className="flex items-center justify-between py-2">
      <span className="text-sm text-slate-600">{label}</span>
      <span className={`inline-flex items-center gap-1.5 text-sm font-medium ${ok ? "text-emerald-600" : "text-red-600"}`}>
        {ok ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />}
        {extra}
      </span>
    </div>
  );
}

export function DashboardView() {
  const t = useTranslations("Dashboard");
  const auth = useAuth();
  const { data, loading } = useApi<DashboardData>("/dashboard", undefined, [auth.company?.id]);
  const health = useApi<HealthResponse>(auth.isSuperAdmin ? "/health" : null, { noCompany: true });

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader title={t("title")} description={t("hello", { name: auth.me?.full_name ?? "" })} />

      {loading || !data ? (
        <LoadingBlock />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {data.is_super_admin && (
            <>
              <Stat icon={Building2} label={t("companies")} value={data.companies_total ?? 0} sub={t("activeCount", { n: data.companies_active ?? 0 })} />
              <Stat icon={UserCog} label={t("users")} value={data.users_total ?? 0} sub={t("lockedCount", { n: data.users_locked ?? 0 })} />
            </>
          )}
          {data.company && data.is_super_admin && (
            <>
              <Stat icon={Users} label={t("companyMembers", { company: data.company.name })} value={data.company.members_active} />
              <Stat icon={IdCard} label={t("companyProfiles", { company: data.company.name })} value={data.company.profiles} />
            </>
          )}
          {!data.is_super_admin && (
            <>
              <Stat icon={Building2} label={t("myCompanies")} value={data.my_companies} />
              <Stat icon={IdCard} label={t("myProfiles")} value={data.my_profiles} />
            </>
          )}
        </div>
      )}

      {!auth.isSuperAdmin && auth.companies.length === 0 && (
        <Card>
          <p className="text-sm text-slate-600">{t("noCompanyYet")}</p>
        </Card>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        {auth.isSuperAdmin && (
          <Card title={t("systemStatus")}>
            {health.loading ? (
              <LoadingBlock />
            ) : health.data ? (
              <div className="divide-y divide-slate-100">
                <StatusRow label={t("api")} ok extra={`v${health.data.version} · ${health.data.environment}`} />
                <StatusRow
                  label={t("database")}
                  ok={health.data.database.status === "ok"}
                  extra={health.data.database.status === "ok" ? `${t("ok")} · ${health.data.database.latency_ms} ms` : t("error")}
                />
                <StatusRow
                  label={t("redis")}
                  ok={health.data.redis.status === "ok"}
                  extra={health.data.redis.status === "ok" ? `${t("ok")} · ${health.data.redis.latency_ms} ms` : t("error")}
                />
                <StatusRow label={t("migration")} ok={!!health.data.migration} extra={health.data.migration ?? "-"} />
              </div>
            ) : (
              <StatusRow label={t("api")} ok={false} extra={t("unreachable")} />
            )}
          </Card>
        )}

        <Card title={t("roadmap")}>
          <ol className="space-y-2">
            {[1, 2, 3, 4, 5, 6].map((n) => {
              const state = n < CURRENT_PHASE ? "done" : n === CURRENT_PHASE ? "current" : "next";
              const Icon = state === "done" ? CheckCircle2 : state === "current" ? Loader2 : CircleDashed;
              return (
                <li key={n} className="flex items-start gap-3 text-sm">
                  <Icon
                    className={`mt-0.5 size-4 shrink-0 ${
                      state === "done" ? "text-emerald-600" : state === "current" ? "text-gold-500" : "text-slate-400"
                    }`}
                  />
                  <span className="flex-1">
                    <span className="font-medium text-navy-700">{t("phase", { n })}</span>
                    <span className="text-slate-600"> · {t(`phases.${n}` as "phases.1")}</span>
                  </span>
                  <span className="text-xs text-slate-500">{t(state)}</span>
                </li>
              );
            })}
          </ol>
        </Card>
      </div>
    </div>
  );
}
