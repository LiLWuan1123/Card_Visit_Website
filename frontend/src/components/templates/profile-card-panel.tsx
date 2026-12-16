"use client";

import { Download, LayoutTemplate, Printer } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Badge, Button, Card, Modal } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useErrorMessage } from "@/lib/hooks";
import { api, apiBlob } from "@/lib/session";
import type { CardExportDetail, ProfileDetail } from "@/lib/types";
import { CardPair, PreviewPlaceholder, usePreview } from "./card-preview";
import { TemplatePicker } from "./template-picker";

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function pdfName(name: string | null | undefined) {
  const slug = (name || "danh-thiep")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/gi, "d")
    .replace(/[^A-Za-z0-9]+/g, "-")
    .replace(/^-|-$/g, "")
    .toLowerCase();
  return `danh-thiep-${slug || "card"}.pdf`;
}

/** Thẻ "Danh thiếp" ở trang chi tiết hồ sơ: xem trước 2 mặt, đổi mẫu (QR giữ nguyên), tải PDF. */
export function ProfileCardPanel({ profile, onChanged }: { profile: ProfileDetail; onChanged: (p: ProfileDetail) => void }) {
  const t = useTranslations("Templates");
  const errorMessage = useErrorMessage();
  const { isSuperAdmin } = useAuth();
  const preview = usePreview({ profile_id: profile.id }, profile.lock_version);
  const item = preview.data?.items[0];
  const [picking, setPicking] = useState(false);
  const [choice, setChoice] = useState("");
  const [busy, setBusy] = useState(false);
  const [pdfBusy, setPdfBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const tpl = profile.template;

  async function changeTemplate(versionId: string) {
    setBusy(true);
    setError(null);
    try {
      const next = await api<ProfileDetail>(`/profiles/${profile.id}/template`, {
        method: "PUT",
        noCompany: true,
        json: { lock_version: profile.lock_version, template_version_id: versionId },
      });
      setPicking(false);
      onChanged(next);
    } catch (err) {
      setError(err instanceof ApiError && err.code === "PROFILE_VERSION_CONFLICT" ? t("conflict") : errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function downloadPdf() {
    setPdfBusy(true);
    setError(null);
    try {
      if (isSuperAdmin) {
        const exp = await api<CardExportDetail>("/exports/cards", {
          method: "POST",
          noCompany: true,
          json: { company_id: profile.company_id, profile_ids: [profile.id], print_settings: { bleed_mm: 2, crop_marks: false } },
        });
        if (exp.status !== "DONE") throw new ApiError(422, "EXPORT_FAILED", exp.error_message ?? "");
        saveBlob(await apiBlob(`/exports/${exp.id}/download`), pdfName(profile.full_name));
      } else {
        saveBlob(await apiBlob(`/me/profiles/${profile.id}/pdf`), pdfName(profile.full_name));
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setPdfBusy(false);
    }
  }

  return (
    <Card
      title={
        <span className="flex items-center gap-2">
          <LayoutTemplate className="size-4" /> {t("cardTitle")}
        </span>
      }
      actions={
        <div className="flex flex-wrap gap-2">
          {profile.can_change_template && (
            <Button size="sm" variant="secondary" onClick={() => (setChoice(""), setPicking(true))}>
              <LayoutTemplate className="size-4" /> {t("changeTemplate")}
            </Button>
          )}
          {profile.can_download_pdf && (
            <Button size="sm" variant="secondary" loading={pdfBusy} onClick={downloadPdf}>
              {isSuperAdmin ? <Printer className="size-4" /> : <Download className="size-4" />} {t("downloadPdf")}
            </Button>
          )}
        </div>
      }
    >
      <div className="space-y-3">
        {error && <Alert>{error}</Alert>}
        {tpl && (
          <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
            <span>
              {t("usingTemplate")}: <strong className="text-slate-900">{tpl.template_name}</strong> v{tpl.version_number}
            </span>
            {tpl.is_default && <Badge tone="navy">{t("companyDefault")}</Badge>}
            {tpl.template_status === "RETIRED" && <Badge tone="amber">{t("retired")}</Badge>}
            {tpl.latest_version_id && (
              <span className="flex items-center gap-2">
                <Badge tone="gold">{t("newVersionAvailable", { n: tpl.latest_version_number ?? "" })}</Badge>
                {profile.can_change_template && (
                  <Button size="sm" variant="ghost" loading={busy} onClick={() => changeTemplate(tpl.latest_version_id!)}>
                    {t("upgrade")}
                  </Button>
                )}
              </span>
            )}
          </div>
        )}
        {!!preview.error && <Alert>{errorMessage(preview.error)}</Alert>}
        {item ? <CardPair front={item.front_html} back={item.back_html} loading={preview.loading} /> : <PreviewPlaceholder />}
        {item?.warnings.includes("QR_NOT_ACTIVE") && <Alert tone="warning">{t("qrNotActiveWarning")}</Alert>}
        <p className="text-xs text-slate-500">{t("qrKeptNote")}</p>
      </div>

      <Modal
        open={picking}
        size="lg"
        title={t("changeTemplate")}
        onClose={() => setPicking(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setPicking(false)}>
              {t("cancel")}
            </Button>
            <Button loading={busy} disabled={!choice || choice === tpl?.version_id} onClick={() => changeTemplate(choice)}>
              {t("applyTemplate")}
            </Button>
          </>
        }
      >
        {error && <Alert>{error}</Alert>}
        <TemplatePicker
          source={{ company_id: profile.company_id, profile_id: profile.id }}
          value={choice}
          currentVersionId={tpl?.version_id}
          currentLabel={tpl ? `${tpl.template_name} v${tpl.version_number}` : null}
          canChoose
          onChange={setChoice}
        />
      </Modal>
    </Card>
  );
}
