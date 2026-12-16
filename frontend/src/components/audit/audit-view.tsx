"use client";

import { ChevronDown, ChevronRight, Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { Fragment, useState } from "react";
import { Alert, Button, Card, EmptyState, Input, LoadingBlock, PageHeader, Pagination, Select, Table, Td } from "@/components/ui";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import type { AuditLog, Page } from "@/lib/types";

const PAGE_SIZE = 30;
const ENTITY_TYPES = ["user", "company", "membership", "department", "position", "brand", "role"];

export function AuditView() {
  const t = useTranslations("Audit");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const fmt = useDateTime();
  const [page, setPage] = useState(1);
  const [entityType, setEntityType] = useState("");
  const [action, setAction] = useState("");
  const [filters, setFilters] = useState({ entity_type: "", action: "" });
  const [open, setOpen] = useState<string | null>(null);
  const list = useApi<Page<AuditLog>>(
    "/audit-logs",
    { noCompany: true, query: { page, page_size: PAGE_SIZE, ...filters } },
    [page, filters],
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader title={t("title")} description={t("description")} />
      <Card>
        <form
          className="mb-4 grid gap-2 sm:grid-cols-[auto_1fr_auto]"
          onSubmit={(e) => {
            e.preventDefault();
            setPage(1);
            setFilters({ entity_type: entityType, action: action.trim() });
          }}
        >
          <Select value={entityType} onChange={(e) => setEntityType(e.target.value)} aria-label={t("entity")}>
            <option value="">{t("allEntities")}</option>
            {ENTITY_TYPES.map((e) => (
              <option key={e} value={e}>
                {t.has(`entities.${e}` as never) ? t(`entities.${e}` as "entities.user") : e}
              </option>
            ))}
          </Select>
          <Input value={action} onChange={(e) => setAction(e.target.value)} placeholder={t("actionPlaceholder")} />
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
            <Table head={["", t("time"), t("actor"), t("action"), t("company"), "IP"]}>
              {list.data.items.map((log) => (
                <Fragment key={log.id}>
                  <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(open === log.id ? null : log.id)}>
                    <Td className="w-6 text-slate-400">
                      {open === log.id ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
                    </Td>
                    <Td className="whitespace-nowrap">{fmt(log.created_at)}</Td>
                    <Td>
                      {log.actor_name ?? "—"}
                      {log.actor_email && <div className="text-xs text-slate-500">{log.actor_email}</div>}
                    </Td>
                    <Td>
                      <span className="font-medium text-navy-700">
                        {t.has(`actions.${log.action}` as never) ? t(`actions.${log.action}` as "actions.user.create") : log.action}
                      </span>
                      <div className="font-mono text-xs text-slate-400">{log.action}</div>
                    </Td>
                    <Td>{log.company_name ?? "—"}</Td>
                    <Td className="font-mono text-xs">{log.ip_address ?? "—"}</Td>
                  </tr>
                  {open === log.id && (
                    <tr>
                      <td colSpan={6} className="bg-slate-50 px-5 py-3">
                        <div className="grid gap-3 text-xs md:grid-cols-2">
                          <div>
                            <p className="mb-1 font-semibold text-slate-600">{t("before")}</p>
                            <pre className="overflow-x-auto rounded bg-white p-2 text-slate-700">{JSON.stringify(log.old_data, null, 2) ?? "—"}</pre>
                          </div>
                          <div>
                            <p className="mb-1 font-semibold text-slate-600">{t("after")}</p>
                            <pre className="overflow-x-auto rounded bg-white p-2 text-slate-700">{JSON.stringify(log.new_data, null, 2) ?? "—"}</pre>
                          </div>
                          <p className="text-slate-500 md:col-span-2">
                            {t("entity")}: {log.entity_type} · {log.entity_id ?? "—"} · request {log.request_id ?? "—"}
                          </p>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </Table>
            <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onPage={setPage} />
          </>
        )}
      </Card>
    </div>
  );
}
