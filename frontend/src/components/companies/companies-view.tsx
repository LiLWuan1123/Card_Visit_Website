"use client";

import { Plus, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Button, Card, EmptyState, Input, LoadingBlock, Modal, PageHeader, Pagination, Select, StatusBadge, Table, Td } from "@/components/ui";
import { Link, useRouter } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useApi, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { Company, Page } from "@/lib/types";
import { CompanyForm, companyToForm, formToPayload } from "./company-form";

const PAGE_SIZE = 20;

export function CompaniesView() {
  const t = useTranslations("Companies");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const router = useRouter();
  const auth = useAuth();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const list = useApi<Page<Company>>(
    "/companies",
    { noCompany: true, query: { page, page_size: PAGE_SIZE, q: search, status } },
    [page, search, status],
  );

  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState(companyToForm());
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function create() {
    setSaving(true);
    setError(null);
    try {
      const company = await api<Company>("/companies", { method: "POST", noCompany: true, json: formToPayload(form) });
      await auth.reload(); // cập nhật ô chọn công ty
      router.push(`/companies/${company.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          <Button onClick={() => { setForm(companyToForm()); setError(null); setCreating(true); }}>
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
            <option value="ACTIVE">{tc("active")}</option>
            <option value="INACTIVE">{tc("inactive")}</option>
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
            <Table head={[t("code"), t("name"), t("members"), tc("status")]}>
              {list.data.items.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50">
                  <Td className="font-mono text-xs">{c.code}</Td>
                  <Td>
                    <Link href={`/companies/${c.id}`} className="font-medium text-navy-700 hover:underline">
                      {c.name}
                    </Link>
                    {c.display_name && <div className="text-xs text-slate-500">{c.display_name}</div>}
                  </Td>
                  <Td>{c.member_count ?? 0}</Td>
                  <Td>
                    <StatusBadge value={c.status} />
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
        size="lg"
        title={t("add")}
        onClose={() => setCreating(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setCreating(false)}>
              {tc("cancel")}
            </Button>
            <Button onClick={create} loading={saving} disabled={!form.code.trim() || !form.name.trim()}>
              {tc("create")}
            </Button>
          </>
        }
      >
        {error && <Alert>{error}</Alert>}
        <CompanyForm value={form} onChange={setForm} />
      </Modal>
    </div>
  );
}
