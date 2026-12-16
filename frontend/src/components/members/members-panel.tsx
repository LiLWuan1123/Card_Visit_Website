"use client";

import { History, Pencil, Search, UserPlus, UserX } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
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
import type { EmploymentStatus, Member, OrgItem, Page, User } from "@/lib/types";
import { OffboardHistoryModal, OffboardModal } from "./offboard-modal";

const PAGE_SIZE = 20;

type AddForm = {
  email: string;
  full_name: string;
  phone: string;
  department_id: string;
  position_id: string;
  employee_code: string;
  start_date: string;
};
const emptyAdd: AddForm = { email: "", full_name: "", phone: "", department_id: "", position_id: "", employee_code: "", start_date: "" };

type EditForm = {
  department_id: string;
  position_id: string;
  employee_code: string;
  start_date: string;
  end_date: string;
  employment_status: EmploymentStatus;
};

function useOrgOptions(companyId: string) {
  const depts = useApi<OrgItem[]>(`/companies/${companyId}/departments`, { query: { status: "ACTIVE" } });
  const positions = useApi<OrgItem[]>(`/companies/${companyId}/positions`, { query: { status: "ACTIVE" } });
  return { departments: depts.data ?? [], positions: positions.data ?? [] };
}

export function MembersPanel({ companyId }: { companyId: string }) {
  const t = useTranslations("Members");
  const to = useTranslations("Offboard");
  const tc = useTranslations("Common");
  const ts = useTranslations("Status");
  const errorMessage = useErrorMessage();
  const fmt = useDateTime();
  const { departments, positions } = useOrgOptions(companyId);

  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const list = useApi<Page<Member>>(
    `/companies/${companyId}/members`,
    {
      query: {
        page,
        page_size: PAGE_SIZE,
        q: search,
        department_id: deptFilter,
        employment_status: statusFilter,
      },
    },
    [page, search, deptFilter, statusFilter],
  );

  // ---- Thêm nhân viên (W1) ----
  const [adding, setAdding] = useState(false);
  const [add, setAdd] = useState<AddForm>(emptyAdd);
  // Kết quả tra email: undefined = chưa biết, null = chưa có tài khoản, User = đã có.
  const [lookup, setLookup] = useState<{ email: string; user: User | null } | null>(null);
  const lookupEmail = add.email.trim();
  const existing = lookup && lookup.email === lookupEmail ? lookup.user : undefined;
  const [addError, setAddError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [created, setCreated] = useState<{ member: Member; temp_password: string | null } | null>(null);

  useEffect(() => {
    // Tra email để biết sẽ tạo tài khoản mới hay liên kết tài khoản có sẵn.
    if (!adding || !/^\S+@\S+\.\S+$/.test(lookupEmail)) return;
    const timer = setTimeout(() => {
      api<{ exists: boolean; user: User | null }>("/users/lookup", { query: { email: lookupEmail } })
        .then((res) => setLookup({ email: lookupEmail, user: res.user }))
        .catch(() => setLookup(null));
    }, 400);
    return () => clearTimeout(timer);
  }, [lookupEmail, adding]);

  async function submitAdd() {
    setSaving(true);
    setAddError(null);
    try {
      const res = await api<{ member: Member; created_user: boolean; temp_password: string | null }>(
        `/companies/${companyId}/members`,
        {
          method: "POST",
          json: {
            email: add.email.trim(),
            full_name: existing ? null : add.full_name.trim() || null,
            phone: existing ? null : add.phone.trim() || null,
            department_id: add.department_id || null,
            position_id: add.position_id || null,
            employee_code: add.employee_code.trim() || null,
            start_date: add.start_date || null,
          },
        },
      );
      setAdding(false);
      setAdd(emptyAdd);
      setCreated({ member: res.member, temp_password: res.temp_password });
      list.reload();
    } catch (err) {
      setAddError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  // ---- Nghỉ việc (W8) ----
  const [offboarding, setOffboarding] = useState<Member | null>(null);
  const [historyOf, setHistoryOf] = useState<Member | null>(null);

  // ---- Sửa nhân viên ----
  const [editing, setEditing] = useState<Member | null>(null);
  const [edit, setEdit] = useState<EditForm | null>(null);
  const [editError, setEditError] = useState<string | null>(null);

  function openEdit(m: Member) {
    setEditError(null);
    setEditing(m);
    setEdit({
      department_id: m.department_id ?? "",
      position_id: m.position_id ?? "",
      employee_code: m.employee_code ?? "",
      start_date: m.start_date ?? "",
      end_date: m.end_date ?? "",
      employment_status: m.employment_status,
    });
  }

  async function submitEdit() {
    if (!editing || !edit) return;
    setSaving(true);
    setEditError(null);
    try {
      await api(`/companies/${companyId}/members/${editing.id}`, {
        method: "PATCH",
        json: {
          department_id: edit.department_id || null,
          position_id: edit.position_id || null,
          employee_code: edit.employee_code.trim() || null,
          start_date: edit.start_date || null,
          end_date: edit.end_date || null,
          employment_status: edit.employment_status,
        },
      });
      setEditing(null);
      list.reload();
    } catch (err) {
      setEditError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  const orgSelects = (
    form: { department_id: string; position_id: string },
    set: (patch: Partial<{ department_id: string; position_id: string }>) => void,
  ) => (
    <>
      <Field label={t("department")}>
        {(id) => (
          <Select id={id} value={form.department_id} onChange={(e) => set({ department_id: e.target.value })}>
            <option value="">—</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Field label={t("position")}>
        {(id) => (
          <Select id={id} value={form.position_id} onChange={(e) => set({ position_id: e.target.value })}>
            <option value="">—</option>
            {positions.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
        )}
      </Field>
    </>
  );

  return (
    <Card
      title={t("title")}
      actions={
        <Button size="sm" onClick={() => { setAddError(null); setAdd(emptyAdd); setAdding(true); }}>
          <UserPlus className="size-3.5" /> {t("add")}
        </Button>
      }
    >
      <form
        className="mb-4 grid gap-2 sm:grid-cols-[1fr_auto_auto_auto]"
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setSearch(q.trim());
        }}
      >
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("searchPlaceholder")} />
        <Select value={deptFilter} onChange={(e) => { setPage(1); setDeptFilter(e.target.value); }} aria-label={t("department")}>
          <option value="">{t("allDepartments")}</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </Select>
        <Select value={statusFilter} onChange={(e) => { setPage(1); setStatusFilter(e.target.value); }} aria-label={tc("status")}>
          <option value="">{t("allStatuses")}</option>
          {(["ACTIVE", "ON_LEAVE", "TERMINATED"] as const).map((s) => (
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
      ) : !list.data || list.data.items.length === 0 ? (
        <EmptyState>{tc("empty")}</EmptyState>
      ) : (
        <>
          <Table head={[t("employee"), t("employeeCode"), t("department"), t("position"), t("startDate"), tc("status"), ""]}>
            {list.data.items.map((m) => (
              <tr key={m.id}>
                <Td>
                  <Link href={`/users/${m.user_id}`} className="font-medium text-navy-700 hover:underline">
                    {m.full_name}
                  </Link>
                  <div className="text-xs text-slate-500">{m.email}</div>
                  {m.user_status !== "ACTIVE" && <StatusBadge value={m.user_status} />}
                </Td>
                <Td className="font-mono text-xs">{m.employee_code ?? "—"}</Td>
                <Td>{m.department_name ?? "—"}</Td>
                <Td>{m.position_name ?? "—"}</Td>
                <Td>{fmt(m.start_date, false)}</Td>
                <Td>
                  <StatusBadge value={m.employment_status} />
                  {m.has_profile && (
                    <span className="ml-1">
                      <Badge tone="gold">{t("hasProfile")}</Badge>
                    </span>
                  )}
                </Td>
                <Td className="whitespace-nowrap text-right">
                  <Button size="sm" variant="ghost" onClick={() => openEdit(m)} aria-label={tc("edit")}>
                    <Pencil className="size-3.5" />
                  </Button>
                  {m.employment_status === "TERMINATED" ? (
                    <Button size="sm" variant="ghost" onClick={() => setHistoryOf(m)} aria-label={to("history")} title={to("history")}>
                      <History className="size-3.5" />
                    </Button>
                  ) : (
                    <Button size="sm" variant="ghost" onClick={() => setOffboarding(m)} aria-label={to("action")} title={to("action")}>
                      <UserX className="size-3.5 text-red-600" />
                    </Button>
                  )}
                </Td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onPage={setPage} />
        </>
      )}

      {/* Thêm nhân viên */}
      <Modal
        open={adding}
        size="lg"
        title={t("add")}
        onClose={() => setAdding(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setAdding(false)}>
              {tc("cancel")}
            </Button>
            <Button onClick={submitAdd} loading={saving} disabled={!add.email.trim() || (existing === null && !add.full_name.trim())}>
              {existing ? t("linkAccount") : t("createAccount")}
            </Button>
          </>
        }
      >
        {addError && <Alert>{addError}</Alert>}
        <Field label={t("email")} required>
          {(id) => <Input id={id} type="email" value={add.email} onChange={(e) => setAdd({ ...add, email: e.target.value })} />}
        </Field>
        {existing ? (
          <Alert tone="info">{t("existingAccount", { name: existing.full_name })}</Alert>
        ) : existing === null ? (
          <Alert tone="info">{t("newAccount")}</Alert>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          {!existing && (
            <>
              <Field label={t("fullName")} required>
                {(id) => <Input id={id} value={add.full_name} onChange={(e) => setAdd({ ...add, full_name: e.target.value })} />}
              </Field>
              <Field label={t("phone")}>
                {(id) => <Input id={id} value={add.phone} onChange={(e) => setAdd({ ...add, phone: e.target.value })} />}
              </Field>
            </>
          )}
          {orgSelects(add, (patch) => setAdd({ ...add, ...patch }))}
          <Field label={t("employeeCode")}>
            {(id) => <Input id={id} value={add.employee_code} onChange={(e) => setAdd({ ...add, employee_code: e.target.value })} />}
          </Field>
          <Field label={t("startDate")}>
            {(id) => <Input id={id} type="date" value={add.start_date} onChange={(e) => setAdd({ ...add, start_date: e.target.value })} />}
          </Field>
        </div>
      </Modal>

      {/* Kết quả thêm nhân viên: mật khẩu tạm hiển thị 1 lần */}
      <Modal
        open={created !== null}
        title={t("addedTitle")}
        onClose={() => setCreated(null)}
        footer={<Button onClick={() => setCreated(null)}>{tc("done")}</Button>}
      >
        {created && (
          <>
            <p className="text-sm text-slate-700">{t("addedText", { name: created.member.full_name, email: created.member.email })}</p>
            {created.temp_password ? (
              <>
                <Alert tone="warning">{t("tempPasswordNotice")}</Alert>
                <SecretBox value={created.temp_password} />
              </>
            ) : (
              <Alert tone="info">{t("linkedNotice")}</Alert>
            )}
          </>
        )}
      </Modal>

      {/* Sửa nhân viên */}
      <Modal
        open={editing !== null}
        size="lg"
        title={editing ? t("editTitle", { name: editing.full_name }) : ""}
        onClose={() => setEditing(null)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>
              {tc("cancel")}
            </Button>
            <Button onClick={submitEdit} loading={saving}>
              {tc("save")}
            </Button>
          </>
        }
      >
        {editError && <Alert>{editError}</Alert>}
        {edit && (
          <>
            {editing?.has_profile && <Alert tone="info">{t("orgSyncNotice")}</Alert>}
            <div className="grid gap-4 sm:grid-cols-2">
              {orgSelects(edit, (patch) => setEdit({ ...edit, ...patch }))}
              <Field label={t("employeeCode")}>
                {(id) => <Input id={id} value={edit.employee_code} onChange={(e) => setEdit({ ...edit, employee_code: e.target.value })} />}
              </Field>
              <Field label={t("employmentStatus")}>
                {(id) => (
                  <Select
                    id={id}
                    value={edit.employment_status}
                    onChange={(e) => setEdit({ ...edit, employment_status: e.target.value as EmploymentStatus })}
                  >
                    {(["ACTIVE", "ON_LEAVE", "TERMINATED"] as const)
                      .filter((s) => s !== "TERMINATED" || editing?.employment_status === "TERMINATED" || !editing?.has_profile)
                      .map((s) => (
                        <option key={s} value={s}>
                          {ts(s)}
                        </option>
                      ))}
                  </Select>
                )}
              </Field>
              <Field label={t("startDate")}>
                {(id) => <Input id={id} type="date" value={edit.start_date} onChange={(e) => setEdit({ ...edit, start_date: e.target.value })} />}
              </Field>
              <Field label={t("endDate")}>
                {(id) => <Input id={id} type="date" value={edit.end_date} onChange={(e) => setEdit({ ...edit, end_date: e.target.value })} />}
              </Field>
            </div>
            {edit.employment_status === "TERMINATED" && editing?.employment_status !== "TERMINATED" && (
              <Alert tone="warning">{t("terminatedNotice")}</Alert>
            )}
            {editing?.employment_status === "TERMINATED" && editing.has_profile && <Alert tone="info">{to("reinstateNotice")}</Alert>}
          </>
        )}
      </Modal>

      {offboarding && (
        <OffboardModal
          companyId={companyId}
          member={offboarding}
          onClose={() => setOffboarding(null)}
          onDone={() => {
            setOffboarding(null);
            list.reload();
          }}
        />
      )}
      {historyOf && <OffboardHistoryModal companyId={companyId} member={historyOf} onClose={() => setHistoryOf(null)} />}
    </Card>
  );
}
