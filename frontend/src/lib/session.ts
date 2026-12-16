/**
 * Phiên đăng nhập phía trình duyệt.
 *
 * - Access token chỉ giữ trong bộ nhớ (biến module), không lưu localStorage.
 * - Refresh token nằm trong cookie httpOnly do backend đặt; gọi /auth/refresh để lấy access token mới.
 * - Chỉ một lần refresh chạy tại một thời điểm (trong tab: dùng chung Promise; giữa các tab:
 *   Web Locks API), vì backend xoay vòng refresh token và coi token cũ bị dùng lại là bị đánh cắp.
 * - Mọi request kèm header X-Company-Id của công ty đang làm việc.
 */

import { ApiError, apiFetch } from "./api";
import type { TokenResponse } from "./types";

const COMPANY_KEY = "dbc.companyId";

let accessToken: string | null = null;
let accessExpiresAt = 0;
let refreshing: Promise<TokenResponse | null> | null = null;
let companyId: string | null = null;

type Listener = () => void;
const unauthenticatedListeners = new Set<Listener>();
const passwordChangeListeners = new Set<Listener>();

export function onUnauthenticated(fn: Listener): () => void {
  unauthenticatedListeners.add(fn);
  return () => unauthenticatedListeners.delete(fn);
}

export function onPasswordChangeRequired(fn: Listener): () => void {
  passwordChangeListeners.add(fn);
  return () => passwordChangeListeners.delete(fn);
}

export function setTokens(token: TokenResponse): void {
  accessToken = token.access_token;
  // Làm mới sớm 30 giây để tránh token hết hạn giữa chừng.
  accessExpiresAt = Date.now() + (token.expires_in - 30) * 1000;
}

export function clearTokens(): void {
  accessToken = null;
  accessExpiresAt = 0;
}

export function getCompanyId(): string | null {
  if (companyId === null && typeof window !== "undefined") {
    companyId = window.localStorage.getItem(COMPANY_KEY);
  }
  return companyId;
}

export function setCompanyId(id: string | null): void {
  companyId = id;
  if (typeof window === "undefined") return;
  if (id) window.localStorage.setItem(COMPANY_KEY, id);
  else window.localStorage.removeItem(COMPANY_KEY);
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function doRefresh(): Promise<TokenResponse | null> {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const token = await apiFetch<TokenResponse>("/auth/refresh", { method: "POST" });
      setTokens(token);
      return token;
    } catch (err) {
      // Tab khác vừa xoay vòng refresh token: trình duyệt đã có cookie mới, thử lại.
      if (err instanceof ApiError && err.code === "REFRESH_RACE") {
        await sleep(300 * (attempt + 1));
        continue;
      }
      clearTokens();
      return null;
    }
  }
  clearTokens();
  return null;
}

/** Lấy access token mới bằng cookie refresh. Trả null nếu phiên đã hết. */
export function refreshSession(): Promise<TokenResponse | null> {
  if (!refreshing) {
    const run = () => doRefresh();
    const locks = typeof navigator !== "undefined" ? navigator.locks : undefined;
    refreshing = ((locks ? locks.request("dbc-refresh", run) : run()) as Promise<TokenResponse | null>).finally(() => {
      refreshing = null;
    });
  }
  return refreshing!;
}

/** Có phiên đăng nhập hợp lệ không (dùng token trong bộ nhớ hoặc refresh bằng cookie). */
export async function hasSession(): Promise<boolean> {
  return (await getAccessToken()) !== null;
}

async function getAccessToken(): Promise<string | null> {
  if (accessToken && Date.now() < accessExpiresAt) return accessToken;
  const token = await refreshSession();
  return token?.access_token ?? null;
}

export type ApiInit = Omit<RequestInit, "body"> & {
  json?: unknown;
  body?: BodyInit;
  query?: Record<string, string | number | boolean | null | undefined>;
  /** Không gửi X-Company-Id (mặc định có gửi nếu đã chọn công ty). */
  noCompany?: boolean;
};

function buildPath(path: string, query?: ApiInit["query"]): string {
  if (!query) return path;
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
  }
  const s = qs.toString();
  return s ? `${path}?${s}` : path;
}

/** Gọi API đã xác thực. 401 ⇒ thử refresh 1 lần; 423 ⇒ báo phải đổi mật khẩu. */
export async function api<T>(path: string, init: ApiInit = {}): Promise<T> {
  const { json, query, noCompany, headers, ...rest } = init;
  const url = buildPath(path, query);

  const send = async (token: string | null) => {
    const h: Record<string, string> = { ...(headers as Record<string, string>) };
    if (token) h.Authorization = `Bearer ${token}`;
    const cid = noCompany ? null : getCompanyId();
    if (cid) h["X-Company-Id"] = cid;
    if (json !== undefined) h["Content-Type"] = "application/json";
    return apiFetch<T>(url, {
      ...rest,
      headers: h,
      body: json !== undefined ? JSON.stringify(json) : rest.body,
    });
  };

  try {
    return await send(await getAccessToken());
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      clearTokens();
      const token = await refreshSession();
      if (token) {
        try {
          return await send(token.access_token);
        } catch (retryErr) {
          handleAuthError(retryErr);
          throw retryErr;
        }
      }
      unauthenticatedListeners.forEach((fn) => fn());
    }
    handleAuthError(err);
    throw err;
  }
}

function handleAuthError(err: unknown) {
  if (err instanceof ApiError && err.status === 423) {
    passwordChangeListeners.forEach((fn) => fn());
  }
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  const token = await apiFetch<TokenResponse>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  setTokens(token);
  return token;
}

export async function logout(): Promise<void> {
  try {
    await apiFetch<void>("/auth/logout", { method: "POST" });
  } finally {
    clearTokens();
    setCompanyId(null);
  }
}

/** Tải file nhị phân đã xác thực (ảnh QR…). 401 ⇒ refresh 1 lần. */
export async function apiBlob(path: string, query?: ApiInit["query"]): Promise<Blob> {
  const url = `/api/v1${buildPath(path, query)}`;
  const send = async (token: string | null) =>
    fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {}, cache: "no-store" });
  let res = await send(await getAccessToken());
  if (res.status === 401) {
    clearTokens();
    const token = await refreshSession();
    if (token) res = await send(token.access_token);
  }
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { error?: { code: string; message: string } } | null;
    throw new ApiError(res.status, body?.error?.code ?? "HTTP_ERROR", body?.error?.message ?? res.statusText);
  }
  return res.blob();
}
