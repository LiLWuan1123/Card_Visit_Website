"use client";

import { Ban, CalendarClock, Check, Copy, Download, ExternalLink, Pause, Play, QrCode, RefreshCw } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Alert, Button, Card, EmptyState, Field, Input, LoadingBlock, Modal, Pagination, Table, Td, Textarea } from "@/components/ui";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import { api, apiBlob } from "@/lib/session";
import type { ProfileQr, QrInfo, ScanStats } from "@/lib/types";
import { QrStatusBadge } from "@/components/profiles/profile-detail";

/** Ảnh QR (cần đăng nhập ⇒ tải bằng fetch rồi hiện qua object URL). */
function QrImage({ profileId, token }: { profileId: string; token: string }) {
  const [state, setState] = useState<{ key: string; url: string | null }>({ key: "", url: null });
  const key = `${profileId}:${token}`;
  useEffect(() => {
    let url: string | null = null;
    let cancelled = false;
    apiBlob(`/profiles/${profileId}/qr/image`, { format: "png", size: 480 }).then(
      (blob) => {
        if (cancelled) return;
        url = URL.createObjectURL(blob);
        setState({ key, url });
      },
      () => !cancelled && setState({ key, url: null }),
    );
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [profileId, key]);
  if (state.key !== key || !state.url) {
    return (
      <div className="flex aspect-square w-full max-w-[200px] items-center justify-center rounded-lg bg-slate-100">
        <QrCode className="size-10 text-slate-300" aria-hidden />
      </div>
    );
  }
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={state.url} alt="QR" className="aspect-square w-full max-w-[200px] rounded-lg border border-slate-200" />;
}

async function download(profileId: string, format: "png" | "svg", name: string) {
  const blob = await apiBlob(`/profiles/${profileId}/qr/image`, { format, size: 1024, download: true });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${name}.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

type Dialog = null | "suspend" | "revoke" | "reissue" | "expiry";

/** Thẻ QR trên trang chi tiết hồ sơ: nhân viên xem/tải; Super Admin quản lý trạng thái. */
export function QrPanel({ profileId, fileName, onChanged }: { profileId: string; fileName: string; onChanged?: () => void }) {
  const t = useTranslations("Qr");
  const tc = useTranslations("Common");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const qr = useApi<ProfileQr>(`/profiles/${profileId}/qr`, { noCompany: true });
  const [dialog, setDialog] = useState<Dialog>(null);
  const [reason, setReason] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [activateNow, setActivateNow] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [scansTick, setScansTick] = useState(0);

  const current = qr.data?.current ?? null;
  const manage = !!qr.data?.can_manage;

  function open(d: Dialog) {
    setError(null);
    setReason("");
    setActivateNow(true);
    setExpiresAt(toLocalInput(current?.expires_at ?? null));
    setDialog(d);
  }

  async function run(path: string, method: "POST" | "PATCH", json?: unknown) {
    setBusy(true);
    setError(null);
    try {
      const next = await api<ProfileQr>(`/profiles/${profileId}/qr/${path}`, { method, json: json ?? {}, noCompany: true });
      qr.setData(next);
      setDialog(null);
      setScansTick((n) => n + 1);
      onChanged?.();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const status = current?.status;
  return (
    <Card
      title={
        <span className="flex items-center gap-2">
          <QrCode className="size-4" /> {t("card")}
        </span>
      }
    >
      {!!qr.error && <Alert>{errorMessage(qr.error)}</Alert>}
      {!qr.data ? (
        <LoadingBlock />
      ) : !current ? (
        <EmptyState>{t("noneYet")}</EmptyState>
      ) : (
        <div className="space-y-4">
          {error && !dialog && <Alert>{error}</Alert>}
          <div className="flex flex-col items-center gap-3">
            <QrImage profileId={profileId} token={current.token} />
            <QrStatusBadge status={status} />
          </div>
          <div className="space-y-1">
            <p className="text-xs text-slate-500">{t("publicLink")}</p>
            <div className="flex items-center gap-1">
              <code className="min-w-0 flex-1 truncate rounded bg-slate-50 px-2 py-1 text-xs text-slate-700">{current.public_url}</code>
              <Button
                size="sm"
                variant="ghost"
                aria-label={t("copyLink")}
                onClick={async () => {
                  await navigator.clipboard?.writeText(current.public_url);
                  setCopied(true);
                  setTimeout(() => setCopied(false), 1500);
                }}
              >
                {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
              </Button>
              <a href={`/card/${current.token}`} target="_blank" rel="noreferrer" aria-label={t("openPublic")} className="rounded p-1 text-navy-700 hover:bg-navy-50">
                <ExternalLink className="size-3.5" />
              </a>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <Button size="sm" variant="secondary" onClick={() => download(profileId, "png", fileName).catch((e) => setError(errorMessage(e)))}>
              <Download className="size-3.5" /> {t("downloadPng")}
            </Button>
            <Button size="sm" variant="secondary" onClick={() => download(profileId, "svg", fileName).catch((e) => setError(errorMessage(e)))}>
              <Download className="size-3.5" /> {t("downloadSvg")}
            </Button>
          </div>
          <dl className="space-y-1 text-xs text-slate-600">
            <InfoRow label={t("createdAt")}>{fmt(current.created_at)}</InfoRow>
            <InfoRow label={t("expiresAt")}>{current.expires_at ? fmt(current.expires_at) : t("noExpiry")}</InfoRow>
            {current.status_reason && <InfoRow label={t("reason")}>{current.status_reason}</InfoRow>}
          </dl>
          {!manage && <p className="text-xs text-slate-500">{t("employeeHint")}</p>}
          {manage && (
            <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-3">
              {(status === "INACTIVE" || status === "SUSPENDED") && (
                <Button size="sm" onClick={() => run("activate", "POST")} loading={busy}>
                  <Play className="size-3.5" /> {t("activate")}
                </Button>
              )}
              {(status === "ACTIVE" || status === "INACTIVE") && (
                <Button size="sm" variant="secondary" onClick={() => open("suspend")}>
                  <Pause className="size-3.5" /> {t("suspend")}
                </Button>
              )}
              {status !== "REVOKED" && (
                <Button size="sm" variant="secondary" onClick={() => open("expiry")}>
                  <CalendarClock className="size-3.5" /> {t("setExpiry")}
                </Button>
              )}
              {status !== "REVOKED" && (
                <Button size="sm" variant="danger" onClick={() => open("revoke")}>
                  <Ban className="size-3.5" /> {t("revoke")}
                </Button>
              )}
              {(status === "REVOKED" || status === "EXPIRED") && (
                <Button size="sm" onClick={() => open("reissue")}>
                  <RefreshCw className="size-3.5" /> {t("reissue")}
                </Button>
              )}
            </div>
          )}
          {manage && qr.data.history.length > 0 && <History items={qr.data.history} />}
        </div>
      )}

      <Modal
        open={dialog !== null}
        title={dialog ? t(`${dialog === "expiry" ? "expiry" : dialog}Title`) : ""}
        onClose={() => setDialog(null)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setDialog(null)}>
              {tc("cancel")}
            </Button>
            {dialog === "expiry" && current?.expires_at && (
              <Button variant="secondary" loading={busy} onClick={() => run("expiry", "PATCH", { expires_at: null })}>
                {t("clearExpiry")}
              </Button>
            )}
            <Button
              variant={dialog === "revoke" ? "danger" : "primary"}
              loading={busy}
              disabled={(dialog === "revoke" && !reason.trim()) || (dialog === "expiry" && !expiresAt)}
              onClick={() => {
                if (dialog === "suspend") run("suspend", "POST", { reason: reason.trim() || null });
                if (dialog === "revoke") run("revoke", "POST", { reason: reason.trim() });
                if (dialog === "reissue") run("reissue", "POST", { activate: activateNow });
                if (dialog === "expiry") run("expiry", "PATCH", { expires_at: new Date(expiresAt).toISOString() });
              }}
            >
              {dialog === "expiry" ? tc("save") : dialog ? t(dialog) : ""}
            </Button>
          </>
        }
      >
        {error && <Alert>{error}</Alert>}
        {dialog === "suspend" && <p className="text-sm text-slate-700">{t("suspendText")}</p>}
        {dialog === "revoke" && <Alert tone="warning">{t("revokeText")}</Alert>}
        {dialog === "reissue" && (
          <>
            <p className="text-sm text-slate-700">{t("reissueText")}</p>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="size-4 accent-navy-700" checked={activateNow} onChange={(e) => setActivateNow(e.target.checked)} />
              {t("reissueActivate")}
            </label>
          </>
        )}
        {(dialog === "suspend" || dialog === "revoke") && (
          <Field label={dialog === "revoke" ? t("reasonRequired") : t("reasonOptional")} required={dialog === "revoke"}>
            {(id) => <Textarea id={id} rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />}
          </Field>
        )}
        {dialog === "expiry" && (
          <>
            <p className="text-sm text-slate-700">{t("expiryText")}</p>
            <Field label={t("expiryLabel")}>
              {(id) => <Input id={id} type="datetime-local" value={expiresAt} onChange={(e) => setExpiresAt(e.target.value)} />}
            </Field>
          </>
        )}
      </Modal>
      {manage && current && <ScansSection key={scansTick} profileId={profileId} />}
    </Card>
  );
}

function InfoRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-2">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-right">{children}</dd>
    </div>
  );
}

function History({ items }: { items: QrInfo[] }) {
  const t = useTranslations("Qr");
  const fmt = useDateTime();
  return (
    <div className="border-t border-slate-100 pt-3">
      <p className="mb-1 text-xs font-semibold text-slate-500">{t("history")}</p>
      <ul className="space-y-1 text-xs">
        {items.map((q) => (
          <li key={q.id} className="flex items-center justify-between gap-2">
            <code className="truncate text-slate-500">…{q.token.slice(-6)}</code>
            <span className="flex items-center gap-2">
              <span className="text-slate-500">{fmt(q.revoked_at ?? q.expires_at ?? q.created_at, false)}</span>
              <QrStatusBadge status={q.status} />
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const SCANS_PAGE = 10;

function ScansSection({ profileId }: { profileId: string }) {
  const t = useTranslations("Qr");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(false);
  const stats = useApi<ScanStats>(`/profiles/${profileId}/qr/scans`, { noCompany: true, query: { page, page_size: SCANS_PAGE } }, [page]);
  const s = stats.data;
  const max = s ? Math.max(1, ...s.by_day.map((d) => d.count)) : 1;
  return (
    <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
      <p className="text-sm font-semibold text-navy-800">{t("scanTitle")}</p>
      {!!stats.error && <Alert>{errorMessage(stats.error)}</Alert>}
      {!s ? (
        <LoadingBlock />
      ) : (
        <>
          <div className="grid grid-cols-3 gap-2 text-center">
            <Stat label={t("scanTotal")} value={s.total} />
            <Stat label={t("scan30")} value={s.last_30_days} />
            <Stat label={t("uniqueIps")} value={s.unique_ips_30_days} />
          </div>
          <div className="flex h-12 items-end gap-px" aria-hidden>
            {s.by_day.map((d) => (
              <div
                key={d.date}
                title={`${d.date}: ${d.count}`}
                className={`flex-1 rounded-t-sm ${d.count ? "bg-navy-500" : "bg-slate-100"}`}
                style={{ height: `${Math.max(6, (d.count / max) * 100)}%` }}
              />
            ))}
          </div>
          <p className="text-xs text-slate-500">{t("ipRetention", { months: s.ip_retention_months })}</p>
          {s.items_total > 0 && (
            <Button size="sm" variant="ghost" onClick={() => setOpen(true)}>
              {t("scanAt")} / {t("ip")} ({s.items_total})
            </Button>
          )}
        </>
      )}
      <Modal open={open} size="lg" title={t("scanTitle")} onClose={() => setOpen(false)}>
        {!s || s.items.length === 0 ? (
          <EmptyState>{t("noScans")}</EmptyState>
        ) : (
          <>
            <Table head={[t("scanAt"), t("ip"), t("outcome"), t("device")]}>
              {s.items.map((i) => (
                <tr key={i.id}>
                  <Td className="whitespace-nowrap">{fmt(i.scanned_at)}</Td>
                  <Td className="font-mono text-xs">{i.ip_address ?? <span className="text-slate-400">{t("ipDeleted")}</span>}</Td>
                  <Td className="whitespace-nowrap text-xs">{t(`outcomes.${i.outcome}`)}</Td>
                  <Td className="max-w-[14rem] truncate text-xs text-slate-500" >{i.user_agent ?? "—"}</Td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={SCANS_PAGE} total={s.items_total} onPage={setPage} />
          </>
        )}
      </Modal>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-slate-50 px-2 py-2">
      <p className="text-lg font-semibold text-navy-800">{value}</p>
      <p className="text-[11px] leading-tight text-slate-500">{label}</p>
    </div>
  );
}
