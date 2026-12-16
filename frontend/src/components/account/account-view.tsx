"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { ChangePasswordForm } from "@/components/auth/change-password-form";
import { Alert, Badge, Button, Card, Field, Input, PageHeader, Select, StatusBadge } from "@/components/ui";
import { ImageUpload } from "@/components/ui/image-upload";
import { usePathname, useRouter } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type { Me } from "@/lib/types";

/** Tài khoản của tôi: sửa tên, SĐT, ảnh, ngôn ngữ; đổi mật khẩu. Email chỉ Super Admin đổi. */
export function AccountView() {
  const t = useTranslations("Account");
  const tc = useTranslations("Common");
  const errorMessage = useErrorMessage();
  const auth = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const me = auth.me!;
  const [form, setForm] = useState(() => ({
    full_name: me.full_name,
    phone: me.phone ?? "",
    avatar_path: me.avatar_path,
    preferred_locale: me.preferred_locale as string,
  }));
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ tone: "error" | "success"; text: string } | null>(null);
  const [pwDone, setPwDone] = useState(false);

  async function save() {
    setSaving(true);
    setMessage(null);
    try {
      const updated = await api<Me>("/auth/me", {
        method: "PATCH",
        noCompany: true,
        json: {
          full_name: form.full_name.trim(),
          phone: form.phone.trim() || null,
          avatar_path: form.avatar_path,
          preferred_locale: form.preferred_locale,
        },
      });
      await auth.reload();
      setMessage({ tone: "success", text: tc("saved") });
      if (updated.preferred_locale !== me.preferred_locale) {
        router.replace(pathname, { locale: updated.preferred_locale });
      }
    } catch (err) {
      setMessage({ tone: "error", text: errorMessage(err) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader title={t("title")} description={me.email} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card
          title={t("profile")}
          actions={
            <Button onClick={save} loading={saving} disabled={!form.full_name.trim()}>
              {tc("save")}
            </Button>
          }
        >
          <div className="space-y-4">
            {message && <Alert tone={message.tone}>{message.text}</Alert>}
            <div>
              <p className="mb-1 text-sm font-medium text-slate-700">{t("avatar")}</p>
              <ImageUpload value={form.avatar_path} onChange={(p) => setForm({ ...form, avatar_path: p })} />
            </div>
            <Field label={t("fullName")} required>
              {(id) => <Input id={id} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />}
            </Field>
            <Field label={t("phone")}>
              {(id) => <Input id={id} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />}
            </Field>
            <Field label={t("email")} hint={t("emailHint")}>
              {(id) => <Input id={id} value={me.email} disabled />}
            </Field>
            <Field label={t("locale")}>
              {(id) => (
                <Select id={id} value={form.preferred_locale} onChange={(e) => setForm({ ...form, preferred_locale: e.target.value })}>
                  <option value="vi">Tiếng Việt</option>
                  <option value="en">English</option>
                </Select>
              )}
            </Field>
          </div>
        </Card>

        <div className="space-y-6">
          <Card title={t("changePassword")}>
            {pwDone ? (
              <Alert tone="success">{t("passwordChanged")}</Alert>
            ) : (
              <ChangePasswordForm onDone={() => setPwDone(true)} />
            )}
          </Card>
          <Card title={t("myCompanies")}>
            {me.is_super_admin && (
              <p className="mb-3">
                <Badge tone="gold">{t("superAdmin")}</Badge>
              </p>
            )}
            {me.companies.length === 0 ? (
              <p className="text-sm text-slate-500">{t("noCompanies")}</p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {me.companies.map((c) => (
                  <li key={c.id} className="flex items-center justify-between py-2 text-sm">
                    <span>{c.display_name || c.name}</span>
                    <StatusBadge value={c.employment_status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
