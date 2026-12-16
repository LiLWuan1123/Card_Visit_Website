"use client";

import { Download, Eye, FileText, Filter, Printer } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { CardPair, PreviewPlaceholder, usePreview } from "@/components/templates/card-preview";
import { saveBlob } from "@/components/templates/profile-card-panel";
import { Alert, Badge, Button, Card, EmptyState, Field, Input, LoadingBlock, Modal, PageHeader, Pagination, Select, Table, Td } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import { api, apiBlob } from "@/lib/session";
import type {
  AvailableTemplate,
  CardExport,
  CardExportDetail,
  ExportCheckItem,
  ExportCheckResult,
  ExportStatus,
  OrgItem,
  Page,
} from "@/lib/types";

const HISTORY_PAGE = 10;

/** /print (Super Admin): in danh thiếp từng người / hàng loạt cho công ty đang chọn. */
export function PrintView() {
  const t = useTranslations("Print");
  const { company } = useAuth();
  const [historyTick, setHistoryTick] = useState(0);
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader title={t("title")} description={company ? `${company.name} · ${t("spec")}` : t("spec")} />
      {company ? (
        <>
          <BatchPrint key={company.id} companyId={company.id} onExported={() => setHistoryTick((n) => n + 1)} />
          <History key={`${company.id}-${historyTick}`} companyId={company.id} />
        </>
      ) : (
        <Alert tone="info">{t("pickCompany")}</Alert>
      )}
    </div>
  );
}

function BatchPrint({ companyId, onExported }: { companyId: string; onExported: () => void }) {
  const t = useTranslations("Print");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const depts = useApi<OrgItem[]>(`/companies/${companyId}/departments`, { noCompany: true, query: { status: "ACTIVE" } });
  const positions = useApi<OrgItem[]>(`/companies/${companyId}/positions`, { noCompany: true, query: { status: "ACTIVE" } });
  const templates = useApi<AvailableTemplate[]>(`/companies/${companyId}/templates`, { noCompany: true });
  const [dept, setDept] = useState("");
  const [pos, setPos] = useState("");
  const [q, setQ] = useState("");
  const [template, setTemplate] = useState("");
  const [bleed, setBleed] = useState(2);
  const [cropMarks, setCropMarks] = useState(false);
  const [result, setResult] = useState<ExportCheckResult | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [checking, setChecking] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [previewing, setPreviewing] = useState<ExportCheckItem | null>(null);

  const filters = { department_ids: dept ? [dept] : [], position_ids: pos ? [pos] : [], q: q.trim() || null };

  async function check() {
    setChecking(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api<ExportCheckResult>("/exports/cards/check", {
        method: "POST",
        noCompany: true,
        json: { company_id: companyId, ...filters, template_version_id: template || null },
      });
      setResult(res);
      setSelected(new Set(res.items.filter((i) => i.eligible).map((i) => i.profile_id!)));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setChecking(false);
    }
  }

  async function exportPdf() {
    setExporting(true);
    setError(null);
    setNotice(null);
    try {
      const exp = await api<CardExportDetail>("/exports/cards", {
        method: "POST",
        noCompany: true,
        json: {
          company_id: companyId,
          profile_ids: [...selected],
          template_version_id: template || null,
          print_settings: { bleed_mm: bleed, crop_marks: cropMarks },
          filters,
        },
      });
      if (exp.status === "DONE") {
        saveBlob(await apiBlob(`/exports/${exp.id}/download`), `danh-thiep-${exp.id.slice(0, 8)}.pdf`);
        setNotice(t("exportDone", { ok: exp.success_records }));
      } else if (exp.status === "FAILED") {
        setError(exp.error_message || t("exportFailed"));
      } else {
        setNotice(t("exportQueued"));
      }
      onExported();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setExporting(false);
    }
  }

  const items = result?.items ?? [];
  const eligible = items.filter((i) => i.eligible);
  const allChecked = eligible.length > 0 && eligible.every((i) => selected.has(i.profile_id!));
  const toggle = (id: string, on: boolean) =>
    setSelected((s) => {
      const next = new Set(s);
      if (on) next.add(id);
      else next.delete(id);
      return next;
    });

  return (
    <Card
      title={
        <span className="flex items-center gap-2">
          <Printer className="size-4" /> {t("batchTitle")}
        </span>
      }
    >
      <div className="space-y-4">
        <form
          className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
          onSubmit={(e) => {
            e.preventDefault();
            check();
          }}
        >
          <Field label={t("department")}>
            {(id) => (
              <Select id={id} value={dept} onChange={(e) => setDept(e.target.value)}>
                <option value="">{t("all")}</option>
                {(depts.data ?? []).map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("position")}>
            {(id) => (
              <Select id={id} value={pos} onChange={(e) => setPos(e.target.value)}>
                <option value="">{t("all")}</option>
                {(positions.data ?? []).map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("search")}>
            {(id) => <Input id={id} value={q} placeholder={t("searchPlaceholder")} onChange={(e) => setQ(e.target.value)} />}
          </Field>
          <Field label={t("template")}>
            {(id) => (
              <Select id={id} value={template} onChange={(e) => setTemplate(e.target.value)}>
                <option value="">{t("ownTemplate")}</option>
                {(templates.data ?? []).map((x) => (
                  <option key={x.version_id} value={x.version_id}>
                    {x.name} v{x.version_number}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("bleed")} hint={t("bleedHint")}>
            {(id) => (
              <Select id={id} value={bleed} onChange={(e) => setBleed(Number(e.target.value))}>
                {[0, 1, 2, 3, 5].map((b) => (
                  <option key={b} value={b}>
                    {b === 0 ? t("noBleed") : `${b} mm`}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <label className="flex items-center gap-2 self-end pb-2 text-sm">
            <input type="checkbox" className="size-4 accent-navy-700" checked={cropMarks} onChange={(e) => setCropMarks(e.target.checked)} />
            {t("cropMarks")}
          </label>
          <div className="flex items-end lg:col-span-2 lg:justify-end">
            <Button type="submit" variant="secondary" loading={checking}>
              <Filter className="size-4" /> {t("check")}
            </Button>
          </div>
        </form>

        {error && <Alert>{error}</Alert>}
        {notice && <Alert tone="success">{notice}</Alert>}

        {result && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-4 py-3 text-sm">
              <span>
                {t("summary", { eligible: result.eligible_count, ineligible: result.ineligible_count })}
                {result.ineligible_count > 0 && <span className="ml-1 text-slate-500">{t("partialOk")}</span>}
              </span>
              <Button loading={exporting} disabled={selected.size === 0} onClick={exportPdf}>
                <FileText className="size-4" /> {t("exportN", { n: selected.size })}
              </Button>
            </div>
            {items.length === 0 ? (
              <EmptyState>{t("noMatch")}</EmptyState>
            ) : (
              <Table
                head={[
                  <input
                    key="all"
                    type="checkbox"
                    className="size-4 accent-navy-700"
                    aria-label={t("selectAll")}
                    checked={allChecked}
                    onChange={(e) => setSelected(new Set(e.target.checked ? eligible.map((i) => i.profile_id!) : []))}
                  />,
                  t("employee"),
                  t("department"),
                  t("template"),
                  t("result"),
                  "",
                ]}
              >
                {items.map((i) => (
                  <tr key={i.membership_id} className={i.eligible ? "hover:bg-slate-50" : "bg-red-50/40"}>
                    <Td>
                      <input
                        type="checkbox"
                        className="size-4 accent-navy-700"
                        aria-label={i.full_name}
                        disabled={!i.eligible}
                        checked={i.eligible && selected.has(i.profile_id!)}
                        onChange={(e) => toggle(i.profile_id!, e.target.checked)}
                      />
                    </Td>
                    <Td>
                      <div className="font-medium text-slate-900">{i.full_name}</div>
                      <div className="text-xs text-slate-500">{[i.employee_code, i.position_name].filter(Boolean).join(" · ") || i.email}</div>
                    </Td>
                    <Td className="text-slate-600">{i.department_name || "—"}</Td>
                    <Td className="text-slate-600">{i.template_name || "—"}</Td>
                    <Td>
                      {i.eligible ? (
                        <Badge tone="green">{t("eligible")}</Badge>
                      ) : (
                        <div className="flex flex-wrap gap-1">
                          {i.reasons.map((r) => (
                            <Badge key={r} tone="red">
                              {t(`reasons.${r}`)}
                            </Badge>
                          ))}
                        </div>
                      )}
                    </Td>
                    <Td className="text-right">
                      {i.profile_id && (
                        <Button size="sm" variant="ghost" onClick={() => setPreviewing(i)} aria-label={t("preview")}>
                          <Eye className="size-4" />
                        </Button>
                      )}
                    </Td>
                  </tr>
                ))}
              </Table>
            )}
          </>
        )}
      </div>
      <Modal open={!!previewing} size="lg" title={previewing ? `${t("preview")} – ${previewing.full_name}` : ""} onClose={() => setPreviewing(null)} footer={<Button variant="secondary" onClick={() => setPreviewing(null)}>{tc("close")}</Button>}>
        {previewing && <PrintPreview item={previewing} bleed={bleed} />}
      </Modal>
    </Card>
  );
}

function PrintPreview({ item, bleed }: { item: ExportCheckItem; bleed: number }) {
  const t = useTranslations("Print");
  const errorMessage = useErrorMessage();
  const preview = usePreview({
    profile_id: item.profile_id,
    template_version_ids: item.template_version_id ? [item.template_version_id] : [],
    bleed_mm: bleed,
    guides: true,
  });
  const p = preview.data?.items[0];
  return (
    <div className="space-y-3">
      {!!preview.error && <Alert>{errorMessage(preview.error)}</Alert>}
      {p ? <CardPair front={p.front_html} back={p.back_html} bleedMm={bleed} /> : <PreviewPlaceholder />}
      <p className="text-xs text-slate-500">{t("previewHelp")}</p>
    </div>
  );
}

export function ExportStatusBadge({ status }: { status: ExportStatus }) {
  const t = useTranslations("Print");
  const tone = status === "DONE" ? "green" : status === "FAILED" ? "red" : "amber";
  return <Badge tone={tone}>{t(`exportStatus.${status}`)}</Badge>;
}

function History({ companyId }: { companyId: string }) {
  const t = useTranslations("Print");
  const tc = useTranslations("Common");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const [page, setPage] = useState(1);
  const list = useApi<Page<CardExport>>("/exports", { noCompany: true, query: { company_id: companyId, page, page_size: HISTORY_PAGE } }, [page]);
  const [detail, setDetail] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const pending = list.data?.items.some((e) => e.status === "QUEUED" || e.status === "RUNNING");
  const { reload } = list;

  // Lô đang chạy ở worker: tải lại mỗi 3 giây tới khi xong.
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(reload, 3000);
    return () => clearInterval(timer);
  }, [pending, reload]);

  async function download(e: CardExport) {
    setError(null);
    try {
      saveBlob(await apiBlob(`/exports/${e.id}/download`), `danh-thiep-${e.created_at.slice(0, 10)}-${e.id.slice(0, 8)}.pdf`);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <Card title={t("historyTitle")}>
      {error && <Alert>{error}</Alert>}
      {!!list.error && <Alert>{errorMessage(list.error)}</Alert>}
      {!list.data ? (
        <LoadingBlock />
      ) : list.data.items.length === 0 ? (
        <EmptyState>{t("noHistory")}</EmptyState>
      ) : (
        <>
          <Table head={[t("createdAt"), t("type"), t("statusLabel"), t("counts"), t("settings"), t("createdBy"), ""]}>
            {list.data.items.map((e) => (
              <tr key={e.id} className="hover:bg-slate-50">
                <Td className="whitespace-nowrap text-slate-600">{fmt(e.created_at)}</Td>
                <Td className="whitespace-nowrap">{t(`type_${e.export_type}`)}</Td>
                <Td>
                  <ExportStatusBadge status={e.status} />
                  {e.error_message && <div className="mt-0.5 max-w-[14rem] truncate text-xs text-red-600">{e.error_message}</div>}
                </Td>
                <Td className="whitespace-nowrap text-sm">
                  <span className="text-emerald-700">{e.success_records}</span> / {e.total_records}
                  {e.skipped_records > 0 && <span className="ml-2 text-slate-500">{t("skippedN", { n: e.skipped_records })}</span>}
                  {e.failed_records > 0 && <span className="ml-2 text-red-600">{t("failedN", { n: e.failed_records })}</span>}
                </Td>
                <Td className="text-xs text-slate-600">
                  {e.template_name || t("ownTemplate")}
                  <div>
                    {t("bleed")}: {e.print_settings.bleed_mm ?? 0} mm{e.print_settings.crop_marks ? ` · ${t("cropMarks")}` : ""}
                  </div>
                </Td>
                <Td className="text-slate-600">{e.created_by_name || "—"}</Td>
                <Td className="whitespace-nowrap text-right">
                  <Button size="sm" variant="ghost" onClick={() => setDetail(e.id)}>
                    {t("details")}
                  </Button>
                  {e.file_available && (
                    <Button size="sm" variant="ghost" onClick={() => download(e)} aria-label={t("download")}>
                      <Download className="size-4" />
                    </Button>
                  )}
                </Td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={HISTORY_PAGE} total={list.data.total} onPage={setPage} />
        </>
      )}
      <Modal open={!!detail} size="lg" title={t("details")} onClose={() => setDetail(null)} footer={<Button variant="secondary" onClick={() => setDetail(null)}>{tc("close")}</Button>}>
        {detail && <ExportItems exportId={detail} />}
      </Modal>
    </Card>
  );
}

function ExportItems({ exportId }: { exportId: string }) {
  const t = useTranslations("Print");
  const errorMessage = useErrorMessage();
  const res = useApi<CardExportDetail>(`/exports/${exportId}`, { noCompany: true });
  if (res.error) return <Alert>{errorMessage(res.error)}</Alert>;
  if (!res.data) return <LoadingBlock />;
  return (
    <Table head={[t("employee"), t("profileVersion"), t("template"), t("result")]}>
      {res.data.items.map((i) => (
        <tr key={i.id}>
          <Td>{i.full_name || "—"}</Td>
          <Td>v{i.version_number}</Td>
          <Td className="text-slate-600">{i.template_name || "—"}</Td>
          <Td>
            {i.status === "OK" ? (
              <Badge tone="green">{t("itemOk")}</Badge>
            ) : (
              <Badge tone={i.status === "FAILED" ? "red" : "amber"}>
                {i.error_code ? (t.has(`reasons.${i.error_code}` as never) ? t(`reasons.${i.error_code}` as "reasons.NO_PROFILE") : i.error_code) : t("itemPending")}
              </Badge>
            )}
          </Td>
        </tr>
      ))}
    </Table>
  );
}
