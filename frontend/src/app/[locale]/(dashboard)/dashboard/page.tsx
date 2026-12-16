import { CheckCircle2, CircleDashed, Loader2, XCircle } from "lucide-react";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { apiFetch, type HealthResponse } from "@/lib/api";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: PageProps<"/[locale]/dashboard">): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "Dashboard" });
  return { title: t("title") };
}

async function loadHealth(): Promise<HealthResponse | null> {
  try {
    return await apiFetch<HealthResponse>("/health");
  } catch {
    return null;
  }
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

const CURRENT_PHASE = 2;

export default async function DashboardPage({ params }: PageProps<"/[locale]/dashboard">) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("Dashboard");
  const health = await loadHealth();

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-navy-800">{t("title")}</h1>
        <p className="mt-1 text-sm text-slate-600">{t("welcome")}</p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 font-semibold text-navy-800">{t("systemStatus")}</h2>
          {health ? (
            <div className="divide-y divide-slate-100">
              <StatusRow label={t("api")} ok extra={`v${health.version} · ${health.environment}`} />
              <StatusRow
                label={t("database")}
                ok={health.database.status === "ok"}
                extra={health.database.status === "ok" ? `${t("ok")} · ${health.database.latency_ms} ms` : t("error")}
              />
              <StatusRow
                label={t("redis")}
                ok={health.redis.status === "ok"}
                extra={health.redis.status === "ok" ? `${t("ok")} · ${health.redis.latency_ms} ms` : t("error")}
              />
              <StatusRow label={t("migration")} ok={!!health.migration} extra={health.migration ?? "-"} />
            </div>
          ) : (
            <StatusRow label={t("api")} ok={false} extra={t("unreachable")} />
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 font-semibold text-navy-800">{t("roadmap")}</h2>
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
        </section>
      </div>
    </div>
  );
}
