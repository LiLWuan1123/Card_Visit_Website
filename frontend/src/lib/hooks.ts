"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useCallback, useEffect, useState } from "react";
import { ApiError } from "./api";
import { api, type ApiInit } from "./session";

/** Dịch lỗi API theo `code` (namespace Errors); thiếu bản dịch thì dùng message của backend. */
export function useErrorMessage() {
  const t = useTranslations("Errors");
  return useCallback(
    (err: unknown): string => {
      if (err instanceof ApiError) {
        return t.has(err.code as never) ? t(err.code as "INTERNAL_ERROR") : err.message;
      }
      return t("NETWORK_ERROR");
    },
    [t],
  );
}

/** Tải dữ liệu từ API; gọi lại khi path/query/`deps` đổi. `path = null` ⇒ không tải. */
export function useApi<T>(path: string | null, init?: ApiInit, deps: unknown[] = []) {
  const [tick, setTick] = useState(0);
  const key = path === null ? null : JSON.stringify([path, init?.query ?? null, tick, ...deps]);
  const [state, setState] = useState<{ key: string | null; data: T | null; error: unknown }>({
    key: null,
    data: null,
    error: null,
  });

  useEffect(() => {
    if (key === null || path === null) return;
    let cancelled = false;
    api<T>(path, init).then(
      (data) => !cancelled && setState({ key, data, error: null }),
      (error) => !cancelled && setState((s) => ({ key, data: s.data, error })),
    );
    return () => {
      cancelled = true;
    };
    // `key` đã gồm path, query và deps.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const reload = useCallback(() => setTick((n) => n + 1), []);
  const setData = useCallback((data: T) => setState((s) => ({ ...s, data })), []);
  return {
    data: state.data,
    error: state.key === key ? state.error : null,
    loading: key !== null && state.key !== key,
    reload,
    setData,
  };
}

export function useDateTime() {
  const format = useFormatter();
  return useCallback(
    (value: string | null | undefined, withTime = true) =>
      value
        ? format.dateTime(new Date(value), withTime ? { dateStyle: "short", timeStyle: "short" } : { dateStyle: "short" })
        : "—",
    [format],
  );
}
