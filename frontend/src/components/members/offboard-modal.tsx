"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Button, EmptyState, Field, Input, LoadingBlock, Modal, Table, Td, Textarea } from "@/components/ui";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { Member, OffboardAction, OffboardingRecord } from "@/lib/types";

const ACTIONS: OffboardAction[] = ["QR_REVOKE", "QR_SUSPEND", "SHOW_LEFT_NOTICE", "QR_EXPIRE_ON", "ARCHIVE_PROFILE", "REVOKE_EDIT"];
// Phương án 1 (khóa QR) loại trừ 2 và 3; thu hồi và tạm khóa loại trừ nhau.
const CONFLICTS: Record<OffboardAction, OffboardAction[]> = {
  QR_REVOKE: ["QR_SUSPEND", "SHOW_LEFT_NOTICE", "QR_EXPIRE_ON"],
  QR_SUSPEND: ["QR_REVOKE", "SHOW_LEFT_NOTICE", "QR_EXPIRE_ON"],
  SHOW_LEFT_NOTICE: ["QR_REVOKE", "QR_SUSPEND"],
  QR_EXPIRE_ON: ["QR_REVOKE", "QR_SUSPEND"],
  ARCHIVE_PROFILE: [],
  REVOKE_EDIT: [],
};

function today(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** Workflow W8: xử lý nghỉ việc ở MỘT công ty. */
export function OffboardModal({ companyId, member, onClose, onDone }: {
  companyId: string;
  member: Member;
  onClose: () => void;
  onDone: () => void;
}) {
  const t = useTranslations("Offboard");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const [actions, setActions] = useState<OffboardAction[]>(member.has_profile ? ["QR_REVOKE", "REVOKE_EDIT"] : []);
  const [date, setDate] = useState(today());
  const [reason, setReason] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function toggle(a: OffboardAction, on: boolean) {
    setActions((cur) => (on ? [...cur.filter((x) => !CONFLICTS[a].includes(x)), a] : cur.filter((x) => x !== a)));
  }

  const needsExpiry = actions.includes("QR_EXPIRE_ON");
  const canSubmit = reason.trim() && date && (!member.has_profile || actions.length > 0) && (!needsExpiry || expiresAt);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await api(`/companies/${companyId}/members/${member.id}/offboard`, {
        method: "POST",
        json: {
          actions: member.has_profile ? actions : [],
          reason: reason.trim(),
          effective_date: date,
          qr_expires_at: needsExpiry ? new Date(expiresAt).toISOString() : null,
        },
      });
      onDone();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open
      size="lg"
      title={t("title", { name: member.full_name })}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {tc("cancel")}
          </Button>
          <Button variant="danger" loading={busy} disabled={!canSubmit} onClick={submit}>
            {t("submit")}
          </Button>
        </>
      }
    >
      {error && <Alert>{error}</Alert>}
      <Alert tone="info">{t("intro")}</Alert>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("effectiveDate")} required>
          {(id) => <Input id={id} type="date" value={date} onChange={(e) => setDate(e.target.value)} />}
        </Field>
      </div>
      <Field label={t("reason")} required>
        {(id) => <Textarea id={id} rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />}
      </Field>
      {member.has_profile ? (
        <fieldset className="space-y-2">
          <legend className="mb-1 text-sm font-medium text-slate-700">{t("options")}</legend>
          {ACTIONS.map((a) => (
            <div key={a}>
              <label className="flex items-start gap-2 text-sm text-slate-800">
                <input
                  type="checkbox"
                  className="mt-0.5 size-4 accent-navy-700"
                  checked={actions.includes(a)}
                  onChange={(e) => toggle(a, e.target.checked)}
                />
                {t(a)}
              </label>
              {a === "QR_EXPIRE_ON" && needsExpiry && (
                <div className="ml-6 mt-2 max-w-xs">
                  <Field label={t("qrExpiresAt")} required>
                    {(id) => <Input id={id} type="datetime-local" value={expiresAt} onChange={(e) => setExpiresAt(e.target.value)} />}
                  </Field>
                </div>
              )}
            </div>
          ))}
          <p className="text-xs text-slate-500">{t("conflictHint")}</p>
        </fieldset>
      ) : (
        <Alert tone="warning">{t("noProfile")}</Alert>
      )}
    </Modal>
  );
}

export function OffboardHistoryModal({ companyId, member, onClose }: { companyId: string; member: Member; onClose: () => void }) {
  const t = useTranslations("Offboard");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const list = useApi<OffboardingRecord[]>(`/companies/${companyId}/members/${member.id}/offboarding`);
  return (
    <Modal open size="lg" title={`${t("history")}: ${member.full_name}`} onClose={onClose}>
      {!!list.error && <Alert>{errorMessage(list.error)}</Alert>}
      {!list.data ? (
        <LoadingBlock />
      ) : list.data.length === 0 ? (
        <EmptyState>{t("historyEmpty")}</EmptyState>
      ) : (
        <Table head={[t("options"), t("effectiveDate"), t("reason"), t("by"), t("at")]}>
          {list.data.map((r) => (
            <tr key={r.id}>
              <Td className="text-xs">{t(r.action)}</Td>
              <Td className="whitespace-nowrap">{fmt(r.effective_date, false)}</Td>
              <Td className="max-w-[12rem] truncate text-slate-600">{r.reason ?? "—"}</Td>
              <Td className="text-slate-600">{r.actor_name ?? "—"}</Td>
              <Td className="whitespace-nowrap text-slate-600">{fmt(r.created_at)}</Td>
            </tr>
          ))}
        </Table>
      )}
    </Modal>
  );
}
