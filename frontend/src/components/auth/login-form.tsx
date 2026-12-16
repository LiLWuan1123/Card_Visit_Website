"use client";

import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Alert, Button, Field, Input } from "@/components/ui";
import { useRouter } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";
import { useErrorMessage } from "@/lib/hooks";

function safeNext(value: string | null): string {
  // Chỉ chấp nhận đường dẫn nội bộ để tránh open redirect.
  return value && value.startsWith("/") && !value.startsWith("//") ? value : "/dashboard";
}

export function LoginForm() {
  const t = useTranslations("Auth");
  const auth = useAuth();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const errorMessage = useErrorMessage();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (auth.status === "authenticated" && auth.me) {
      router.replace(auth.me.must_change_password ? "/change-password" : next);
    }
  }, [auth.status, auth.me, next, router]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await auth.login(email.trim(), password);
      // useEffect phía trên chuyển trang khi đã tải xong thông tin người dùng.
    } catch (err) {
      setError(errorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <form className="space-y-4" onSubmit={onSubmit} noValidate>
      {error && <Alert>{error}</Alert>}
      <Field label={t("email")} required>
        {(id) => (
          <Input
            id={id}
            type="email"
            autoComplete="username"
            autoFocus
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        )}
      </Field>
      <Field label={t("password")} required>
        {(id) => (
          <Input
            id={id}
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        )}
      </Field>
      <Button type="submit" className="w-full" loading={submitting} disabled={!email || !password}>
        {t("submit")}
      </Button>
    </form>
  );
}
