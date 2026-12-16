"use client";

import { Plus, Search, ShieldCheck } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Card,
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
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { Page, User, UserDetail } from "@/lib/types";

const PAGE_SIZE = 20;

export function UsersView() {
  const t = useTranslations("Users");
  const tc = useTranslations("Common");
  const ts = useTranslations("Status");
  const errorMessage = useErrorMessage();
  const fmt = useDateTime();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const list = useApi<Page<User>>(
    "/users",
    { noCompany: true, query: { page, page_size: PAGE_SIZE, q: search, status } },
    [page, search, status],
  );

  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ email: "", full_name: "", phone: "", is_super_admin: false });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ user: UserDetail; temp_password: string } | null>(null);

  async function create() {
    setSaving(true);
    setError(null);
    try {
      const res = await api<{ user: UserDetail; temp_password: string }>("/users", {
        method: "POST",
        noCompany: true,
        json: { email: form.email.trim(), full_name: form.full_name.trim(), phone: form.phone.trim() || null, is_super_admin: form.is_super_admin },
      });
      setCreating(false);
      setCreated(res);
      list.reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          <Button onClick={() => { setForm({ email: "", full_name: "", phone: "", is_super_admin: false }); setError(null); setCreating(true); }}>
            <Plus className="size-4" /> {t("add")}
          </Button>
        }
      />
      <Card>
        <form
          className="mb-4 grid gap-2 sm:grid-cols-[1fr_auto_auto]"
          onSubmit={(e) => {
            e.preventDefault();
            setPage(1);
            setSearch(q.trim());
          }}
        >
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("searchPlaceholder")} />
          <Select value={status} onChange={(e) => { setPage(1); setStatus(e.target.value); }} aria-label={tc("status")}>
            <option value="">{tc("allStatuses")}</option>
            {(["ACTIVE", "LOCKED", "DISABLED"] as const).map((s) => (
              <option key={s} value={s}>
                {ts(s)}
              </option>
            ))}
          </Select>
          <Button type="submit" variant="secondary">
            <Search className="size-4" /> {tc("search")}
          </Button>
        </form>
        {list.error ? (
          <Alert>{errorMessage(list.error)}</Alert>
        ) : list.loading && !list.data ? (
          <LoadingBlock />
        ) : !list.data?.items.length ? (
          <EmptyState>{tc("empty")}</EmptyState>
        ) : (
          <>
            <Table head={[t("name"), t("email"), t("lastLogin"), tc("status")]}>
              {list.data.items.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50">
                  <Td>
                    <Link href={`/users/${u.id}`} className="inline-flex items-center gap-1.5 font-medium text-navy-700 hover:underline">
                      {u.full_name}
                      {u.is_super_admin && <ShieldCheck className="size-4 text-gold-500" aria-label={t("superAdmin")} />}
                    </Link>
                  </Td>
                  <Td className="text-slate-600">{u.email}</Td>
                  <Td className="text-slate-600">{fmt(u.last_login_at)}</Td>
                  <Td>
                    <div className="flex flex-wrap gap-1">
                      <StatusBadge value={u.status} />
                      {u.must_change_password && <Badge tone="amber">{t("mustChange")}</Badge>}
                    </div>
                  </Td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onPage={setPage} />
          </>
        )}
      </Card>

      <Modal
        open={creating}
        title={t("add")}
        onClose={() => setCreating(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setCreating(false)}>
              {tc("cancel")}
            </Button>
            <Button onClick={create} loading={saving} disabled={!form.email.trim() || !form.full_name.trim()}>
              {tc("create")}
            </Button>
          </>
        }
      >
        {error && <Alert>{error}</Alert>}
        <Alert tone="info">{t("addHint")}</Alert>
        <Field label={t("email")} required>
          {(id) => <Input id={id} type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />}
        </Field>
        <Field label={t("name")} required>
          {(id) => <Input id={id} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />}
        </Field>
        <Field label={t("phone")}>
          {(id) => <Input id={id} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />}
        </Field>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={form.is_super_admin} onChange={(e) => setForm({ ...form, is_super_admin: e.target.checked })} />
          {t("makeSuperAdmin")}
        </label>
      </Modal>

      <Modal open={created !== null} title={t("createdTitle")} onClose={() => setCreated(null)} footer={<Button onClick={() => setCreated(null)}>{tc("done")}</Button>}>
        {created && (
          <>
            <p className="text-sm text-slate-700">{t("createdText", { email: created.user.email })}</p>
            <Alert tone="warning">{t("tempPasswordNotice")}</Alert>
            <SecretBox value={created.temp_password} />
          </>
        )}
      </Modal>
    </div>
  );
}
