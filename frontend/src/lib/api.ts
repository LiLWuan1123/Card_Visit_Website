/**
 * Gọi API backend.
 * - Phía server (SSR): gọi thẳng BACKEND_INTERNAL_URL trong mạng Docker.
 * - Phía trình duyệt: gọi đường dẫn tương đối /api/... (cùng origin).
 * Lỗi theo định dạng { error: { code, message, details, request_id } }, `code` là khóa i18n.
 */

export type ApiErrorBody = {
  error: { code: string; message: string; details?: Record<string, unknown>; request_id?: string };
};

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public requestId?: string,
    public details?: Record<string, unknown>,
  ) {
    super(message);
  }
}

function baseUrl(): string {
  if (typeof window === "undefined") {
    return process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000";
  }
  return "";
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${baseUrl()}/api/v1${path}`, {
    ...init,
    headers: { Accept: "application/json", ...init?.headers },
    cache: "no-store",
  });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok && !(body && "status" in body)) {
    const err = (body as ApiErrorBody | null)?.error;
    throw new ApiError(
      res.status,
      err?.code ?? "HTTP_ERROR",
      err?.message ?? res.statusText,
      err?.request_id,
      err?.details,
    );
  }
  return body as T;
}

export type HealthResponse = {
  status: "ok" | "degraded";
  version: string;
  environment: string;
  database: { status: "ok" | "error"; latency_ms?: number | null };
  redis: { status: "ok" | "error"; latency_ms?: number | null };
  migration: string | null;
};
