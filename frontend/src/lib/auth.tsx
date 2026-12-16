"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  api,
  getCompanyId,
  hasSession,
  login as sessionLogin,
  logout as sessionLogout,
  onPasswordChangeRequired,
  onUnauthenticated,
  setCompanyId,
} from "./session";
import type { Company, Me, Page, TokenResponse } from "./types";

export type CompanyOption = { id: string; code: string; name: string };

type AuthState = {
  status: "loading" | "authenticated" | "anonymous";
  me: Me | null;
  /** Công ty có thể chọn ở ô "Công ty đang làm việc". */
  companies: CompanyOption[];
  company: CompanyOption | null;
  isSuperAdmin: boolean;
  setCompany: (id: string) => void;
  reload: () => Promise<void>;
  login: (email: string, password: string) => Promise<TokenResponse>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

type Snapshot = { me: Me; companies: CompanyOption[]; companyId: string | null };

/** Tải thông tin người dùng + danh sách công ty chọn được. null = chưa đăng nhập. */
async function fetchSnapshot(): Promise<Snapshot | null> {
  // Chưa đăng nhập ⇒ dừng sớm, không gọi tiếp API (tránh loạt lỗi 401 vô ích).
  if (!(await hasSession())) return null;
  try {
    const me = await api<Me>("/auth/me", { noCompany: true });
    let companies: CompanyOption[] = me.companies.map((c) => ({
      id: c.id,
      code: c.code,
      name: c.display_name || c.name,
    }));
    if (me.is_super_admin && !me.must_change_password) {
      // Super Admin chọn được mọi công ty.
      const page = await api<Page<Company>>("/companies", { noCompany: true, query: { page_size: 100 } });
      companies = page.items.map((c) => ({ id: c.id, code: c.code, name: c.display_name || c.name }));
    }
    const stored = getCompanyId();
    const companyId = companies.find((c) => c.id === stored)?.id ?? companies[0]?.id ?? null;
    return { me, companies, companyId };
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<AuthState["status"]>("loading");
  const [me, setMe] = useState<Me | null>(null);
  const [companies, setCompanies] = useState<CompanyOption[]>([]);
  const [companyId, setCompanyIdState] = useState<string | null>(null);

  const apply = useCallback((snap: Snapshot | null) => {
    if (!snap) {
      setMe(null);
      setStatus("anonymous");
      return;
    }
    setCompanyId(snap.companyId);
    setCompanyIdState(snap.companyId);
    setCompanies(snap.companies);
    setMe(snap.me);
    setStatus("authenticated");
  }, []);

  const load = useCallback(async () => apply(await fetchSnapshot()), [apply]);

  useEffect(() => {
    // Access token còn trong bộ nhớ (chuyển trang trong app) thì dùng luôn; nếu không,
    // api() tự refresh bằng cookie. Hết phiên ⇒ trạng thái anonymous.
    fetchSnapshot().then(apply);
    const off1 = onUnauthenticated(() => {
      setMe(null);
      setStatus("anonymous");
    });
    const off2 = onPasswordChangeRequired(() => {
      setMe((m) => (m ? { ...m, must_change_password: true } : m));
    });
    return () => {
      off1();
      off2();
    };
  }, [apply]);

  const value = useMemo<AuthState>(
    () => ({
      status,
      me,
      companies,
      company: companies.find((c) => c.id === companyId) ?? null,
      isSuperAdmin: !!me?.is_super_admin,
      setCompany: (id: string) => {
        setCompanyId(id);
        setCompanyIdState(id);
      },
      reload: load,
      login: async (email, password) => {
        const token = await sessionLogin(email, password);
        await load();
        return token;
      },
      logout: async () => {
        await sessionLogout();
        setMe(null);
        setStatus("anonymous");
      },
    }),
    [status, me, companies, companyId, load],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth phải nằm trong <AuthProvider>");
  return ctx;
}
