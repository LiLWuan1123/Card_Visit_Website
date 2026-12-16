"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Alert, Button, Field, Input, LoadingBlock } from "@/components/ui";
import { useRouter } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useErrorMessage } from "@/lib/hooks";
import { api, setTokens } from "@/lib/session";
import type { TokenResponse } from "@/lib/types";

/** Đổi mật khẩu: bắt buộc sau khi Super Admin đặt lại, hoặc người dùng tự đổi. */
export function ChangePasswordForm({ onDone }: { onDone?: () => void }) {
  const t = useTranslations("Auth");
  const auth = useAuth();
  const router = useRouter();
  const errorMessage = useErrorMessage();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (auth.status === "anonymous") router.replace("/login");
  }, [auth.status, router]);

  if (auth.status !== "authenticated") return <LoadingBlock />;

  const mismatch = confirm.length > 0 && next !== confirm;

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (next !== confirm) return;
    setError(null);
    setSubmitting(true);
    try {
      const token = await api<TokenResponse>("/auth/change-password", {
        method: "POST",
        noCompany: true,
        json: { current_password: current, new_password: next },
      });
      setTokens(token);
      await auth.reload();
      if (onDone) onDone();
      else router.replace("/dashboard");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="space-y-4" onSubmit={onSubmit}>
      {auth.me?.must_change_password && <Alert tone="warning">{t("mustChangeNotice")}</Alert>}
      {error && <Alert>{error}</Alert>}
      <Field label={t("currentPassword")} required>
        {(id) => (
          <Input id={id} type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} />
        )}
      </Field>
      <Field label={t("newPassword")} hint={t("passwordRule")} required>
        {(id) => (
          <Input id={id} type="password" autoComplete="new-password" required minLength={8} value={next} onChange={(e) => setNext(e.target.value)} />
        )}
      </Field>
      <Field label={t("confirmPassword")} error={mismatch ? t("passwordMismatch") : null} required>
        {(id) => (
          <Input id={id} type="password" autoComplete="new-password" required value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        )}
      </Field>
      <Button type="submit" className="w-full" loading={submitting} disabled={!current || !next || next !== confirm}>
        {t("changePasswordSubmit")}
      </Button>
    </form>
  );
}
