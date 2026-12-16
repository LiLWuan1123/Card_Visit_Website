"use client";

import { ImageIcon, Upload, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import { useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import { Button } from "./index";

/** Chọn ảnh (PNG/JPEG/WEBP ≤ 5 MB) ⇒ upload ⇒ trả đường dẫn /media/... */
export function ImageUpload({ value, onChange }: { value: string | null; onChange: (path: string | null) => void }) {
  const t = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const input = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onFile(file: File) {
    setUploading(true);
    setError(null);
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await api<{ path: string }>("/uploads/images", { method: "POST", body: form, noCompany: true });
      onChange(res.path);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUploading(false);
      if (input.current) input.current.value = "";
    }
  }

  return (
    <div className="space-y-1">
      <div className="flex items-center gap-3">
        <div className="flex size-14 items-center justify-center overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
          {value ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={value} alt="" className="size-full object-contain" />
          ) : (
            <ImageIcon className="size-5 text-slate-400" aria-hidden />
          )}
        </div>
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="hidden"
          onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])}
        />
        <Button size="sm" variant="secondary" loading={uploading} onClick={() => input.current?.click()}>
          <Upload className="size-3.5" /> {t("upload")}
        </Button>
        {value && (
          <Button size="sm" variant="ghost" onClick={() => onChange(null)} aria-label={t("remove")}>
            <X className="size-3.5" />
          </Button>
        )}
      </div>
      <p className="text-xs text-slate-500">{t("imageHint")}</p>
      {error && <p className="text-xs text-red-600">{error}</p>}
    </div>
  );
}
