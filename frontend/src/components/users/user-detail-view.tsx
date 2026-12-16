"use client";

import { ArrowLeft, KeyRound, Lock, Mail, ShieldCheck, Unlock, UserX } from "lucide-react";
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
  Input,
  LoadingBlock,
  Modal,
  PageHeader,
  Pagination,
  SecretBox,
  Select,
  StatusBadge,
  Table,
  Td,
} from "@/components/ui";
import { Link } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { LoginHistory, Page, UserDetail, UserStatus } from "@/lib/types";

type Action = { kind: "status"; status: UserStatus } | { kind: "reset" } | { kind: "superAdmin"; value: boolean };

export function UserDetailView({ userId }: { userId: string }) {
  const t = useTranslations("Users");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const fmt = useDateTime();
  const auth = useAuth();
  const { data: user, error, loading, setData } = useApi<UserDetail>(`/users/${userId}`, { noCompany: true });

  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ tone: "error" | "success"; text: string } | null>(null);
  const [action, setAction] = useState<Action | null>(null);
  const [tempPassword, setTempPassword] = useState<string | null>(null);
  const [emailOpen, setEmailOpen] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [emailError, setEmailError] = useState<string | null>(null);

  const [historyPage, setHistoryPage] = useState(1);
  const history = useApi<Page<LoginHistory>>(
    `/users/${userId}/login-history`,
    { noCompany: true, query: { page: historyPage, page_size: 10 } },
    [historyPage],
  );

  if (error) return <Alert>{errorMessage(error)}</Alert>;
  if (loading || !user) return <LoadingBlock />;
  const isSelf = user.id === auth.me?.id;

  async function run<T>(fn: () => Promise<T>, success?: string): Promise<T | null> {
    setSaving(true);
    setMessage(null);
    try {
      const res = await fn();
      if (success) setMessage({ tone: "success", text: success });
      return res;
    } catch (err) {
      setMessage({ tone: "error", text: errorMessage(err) });
      return null;
    } finally {
      setSaving(false);
    }
  }

  async function confirmAction() {
    if (!action) return;
    if (action.kind === "reset") {
      const res = await run(() => api<{ temp_password: string }>(`/users/${userId}/reset-password`, { method: "POST", noCompany: true }));
      if (res) {
        setTempPassword(res.temp_password);
        setData({ ...user!, must_change_password: true });
      }
    } else if (action.kind === "status") {
      const updated = await run(
        () => api<UserDetail>(`/users/${userId}/status`, { method: "PATCH", noCompany: true, json: { status: action.status } }),
        tc("saved"),
      );
      if (updated) setData(updated);
    } else {
      const updated = await run(
        () => api<UserDetail>(`/users/${userId}`, { method: "PATCH", noCompany: true, json: { is_super_admin: action.value } }),
        tc("saved"),
      );
      if (updated) setData(updated);
    }
    setAction(null);
  }

  async function changeEmail() {
    setEmailError(null);
    setSaving(true);
    try {
      const updated = await api<UserDetail>(`/users/${userId}/email`, {
        method: "PATCH",
        noCompany: true,
        json: { email: newEmail.trim() },
      });
      setData(updated);
      setEmailOpen(false);
      setMessage({ tone: "success", text: t("emailChanged") });
    } catch (err) {
      setEmailError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  const confirmText: Record<string, { title: string; message: string; label: string; danger: boolean }> = {
    reset: { title: t("resetPassword"), message: t("resetConfirm"), label: t("resetPassword"), danger: false },
    LOCKED: { title: t("lock"), message: t("lockConfirm"), label: t("lock"), danger: true },
    DISABLED: { title: t("disable"), message: t("disableConfirm"), label: t("disable"), danger: true },
    ACTIVE: { title: t("unlock"), message: t("unlockConfirm"), label: t("unlock"), danger: false },
    superOn: { title: t("grantSuperAdmin"), message: t("grantSuperAdminConfirm"), label: t("grantSuperAdmin"), danger: false },
    superOff: { title: t("revokeSuperAdmin"), message: t("revokeSuperAdminConfirm"), label: t("revokeSuperAdmin"), danger: true },
  };
  const confirmKey =
    action?.kind === "reset" ? "reset" : action?.kind === "status" ? action.status : action?.kind === "superAdmin" ? (action.value ? "superOn" : "superOff") : null;
  const confirm = confirmKey ? confirmText[confirmKey] : null;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <Link href="/users" className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-navy-700">
        <ArrowLeft className="size-4" /> {t("backToList")}
      </Link>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-2">
            {user.full_name}
            <StatusBadge value={user.status} />
            {user.is_super_admin && <Badge tone="gold">{t("superAdmin")}</Badge>}
            {user.must_change_password && <Badge tone="amber">{t("mustChange")}</Badge>}
          </span>
        }
        description={user.email}
      />
      {message && <Alert tone={message.tone}>{message.text}</Alert>}

      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <UserInfoCard key={user.created_at + user.full_name + (user.phone ?? "")} user={user} onSaved={(u) => { setData(u); setMessage({ tone: "success", text: tc("saved") }); }} />

        <Card title={t("actions")}>
          <div className="flex flex-col gap-2">
            <Button variant="secondary" onClick={() => setAction({ kind: "reset" })}>
              <KeyRound className="size-4" /> {t("resetPassword")}
            </Button>
            <Button variant="secondary" onClick={() => { setNewEmail(user.email); setEmailError(null); setEmailOpen(true); }}>
              <Mail className="size-4" /> {t("changeEmail")}
            </Button>
            {user.status === "ACTIVE" ? (
              <>
                <Button variant="secondary" disabled={isSelf} onClick={() => setAction({ kind: "status", status: "LOCKED" })}>
                  <Lock className="size-4" /> {t("lock")}
                </Button>
                <Button variant="secondary" disabled={isSelf} onClick={() => setAction({ kind: "status", status: "DISABLED" })}>
                  <UserX className="size-4" /> {t("disable")}
                </Button>
              </>
            ) : (
              <Button variant="secondary" onClick={() => setAction({ kind: "status", status: "ACTIVE" })}>
                <Unlock className="size-4" /> {t("unlock")}
              </Button>
            )}
            <Button
              variant="secondary"
              disabled={isSelf}
              onClick={() => setAction({ kind: "superAdmin", value: !user.is_super_admin })}
            >
              <ShieldCheck className="size-4" /> {user.is_super_admin ? t("revokeSuperAdmin") : t("grantSuperAdmin")}
            </Button>
            <p className="text-xs text-slate-500">{t("sessionNotice")}</p>
          </div>
        </Card>
      </div>

      <Card title={t("memberships")}>
        {user.memberships.length === 0 ? (
          <EmptyState>{t("noMemberships")}</EmptyState>
        ) : (
          <Table head={[t("company"), t("employeeCode"), t("department"), t("position"), tc("status")]}>
            {user.memberships.map((m) => (
              <tr key={m.membership_id}>
                <Td>
                  <Link href={`/companies/${m.company_id}`} className="font-medium text-navy-700 hover:underline">
                    {m.company_name}
                  </Link>
                </Td>
                <Td className="font-mono text-xs">{m.employee_code ?? "—"}</Td>
                <Td>{m.department_name ?? "—"}</Td>
                <Td>{m.position_name ?? "—"}</Td>
                <Td>
                  <StatusBadge value={m.employment_status} />
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <Card title={t("loginHistory")}>
        {history.loading && !history.data ? (
          <LoadingBlock />
        ) : !history.data?.items.length ? (
          <EmptyState>{tc("empty")}</EmptyState>
        ) : (
          <>
            <Table head={[t("time"), t("result"), "IP", t("device")]}>
              {history.data.items.map((h) => (
                <tr key={h.id}>
                  <Td className="whitespace-nowrap">{fmt(h.created_at)}</Td>
                  <Td>
                    {h.success ? <Badge tone="green">{t("loginOk")}</Badge> : <Badge tone="red">{h.failure_reason ?? t("loginFail")}</Badge>}
                  </Td>
                  <Td className="font-mono text-xs">{h.ip_address ?? "—"}</Td>
                  <Td className="max-w-xs truncate text-xs text-slate-500" >{h.user_agent ?? "—"}</Td>
                </tr>
              ))}
            </Table>
            <Pagination page={historyPage} pageSize={10} total={history.data.total} onPage={setHistoryPage} />
          </>
        )}
      </Card>

      {confirm && (
        <ConfirmDialog
          open
          title={confirm.title}
          message={confirm.message}
          confirmLabel={confirm.label}
          danger={confirm.danger}
          loading={saving}
          onConfirm={confirmAction}
          onClose={() => setAction(null)}
        />
      )}

      <Modal open={tempPassword !== null} title={t("resetDoneTitle")} onClose={() => setTempPassword(null)} footer={<Button onClick={() => setTempPassword(null)}>{tc("done")}</Button>}>
        <Alert tone="warning">{t("tempPasswordNotice")}</Alert>
        {tempPassword && <SecretBox value={tempPassword} />}
      </Modal>

      <Modal
        open={emailOpen}
        title={t("changeEmail")}
        onClose={() => setEmailOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setEmailOpen(false)}>
              {tc("cancel")}
            </Button>
            <Button onClick={changeEmail} loading={saving} disabled={!newEmail.trim() || newEmail.trim() === user.email}>
              {tc("save")}
            </Button>
          </>
        }
      >
        {emailError && <Alert>{emailError}</Alert>}
        <Alert tone="warning">{t("changeEmailNotice")}</Alert>
        <Field label={t("newEmail")} required>
          {(id) => <Input id={id} type="email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} />}
        </Field>
      </Modal>
    </div>
  );
}

function UserInfoCard({ user, onSaved }: { user: UserDetail; onSaved: (u: UserDetail) => void }) {
  const t = useTranslations("Users");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const fmt = useDateTime();
  const [form, setForm] = useState(() => ({
    full_name: user.full_name,
    phone: user.phone ?? "",
    preferred_locale: user.preferred_locale as string,
  }));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const updated = await api<UserDetail>(`/users/${user.id}`, {
        method: "PATCH",
        noCompany: true,
        json: { full_name: form.full_name.trim(), phone: form.phone.trim() || null, preferred_locale: form.preferred_locale },
      });
      onSaved(updated);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card
      title={t("info")}
      actions={
        <Button onClick={save} loading={saving} disabled={!form.full_name.trim()}>
          {tc("save")}
        </Button>
      }
    >
      {error && (
        <div className="mb-4">
          <Alert>{error}</Alert>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("name")} required>
          {(id) => <Input id={id} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />}
        </Field>
        <Field label={t("phone")}>
          {(id) => <Input id={id} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />}
        </Field>
        <Field label={t("email")} hint={t("emailHint")}>
          {(id) => <Input id={id} value={user.email} disabled />}
        </Field>
        <Field label={t("locale")}>
          {(id) => (
            <Select id={id} value={form.preferred_locale} onChange={(e) => setForm({ ...form, preferred_locale: e.target.value })}>
              <option value="vi">Tiếng Việt</option>
              <option value="en">English</option>
            </Select>
          )}
        </Field>
        <p className="text-xs text-slate-500 sm:col-span-2">
          {t("createdAt")}: {fmt(user.created_at)} · {t("lastLogin")}: {fmt(user.last_login_at)}
          {user.locked_until && new Date(user.locked_until) > new Date() && ` · ${t("tempLockedUntil", { time: fmt(user.locked_until) })}`}
        </p>
      </div>
    </Card>
  );
}
