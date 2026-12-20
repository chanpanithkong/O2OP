"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiFetch, clearTokens, getAccessToken, setTokens } from "@/lib/api";
import { DICTIONARY, Lang, setCurrentLang, translate, tStatus } from "@/lib/i18n";

export interface BranchOption {
  id: string;
  code: string;
  name_en: string;
  name_km?: string;
  shop_id: string;
  currency: string;
  paused: boolean;
}

/** Pages customers and new owners open without a staff account. */
export function isPublicPath(p: string): boolean {
  return p === "/login" || p === "/reset-password" || p === "/signup" || p.startsWith("/s/") || p.startsWith("/q/");
}

export interface UserProfile {
  id: string;
  username: string;
  email: string;
  full_name_en: string;
  full_name_km?: string;
  phone: string;
  role_code: string;
  role_name_en: string;
  role_name_km?: string;
  branch_id?: string | null;
  preferred_lang: Lang;
  mfa_enabled?: boolean;
  permissions: Record<string, Record<string, boolean>>;
}

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  lang: Lang;
  setLang: (l: Lang) => void;
  exchangeRate: number;
  setExchangeRate: (r: number) => void;
  reloadBranches: () => Promise<void>;
  branches: BranchOption[];
  activeBranchId: string;
  setActiveBranchId: (id: string) => void;
  t: (typeof DICTIONARY)[Lang];
  tr: (text: string, vars?: Record<string, string | number | null | undefined>) => string;
  ts: (status: string) => string;
  can: (module: string, action?: string) => boolean;
  login: (username: string, password: string, totpCode?: string) => Promise<boolean>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [lang, setLangState] = useState<Lang>("km");
  const [exchangeRate, setExchangeRate] = useState<number>(4050);
  const [branches, setBranches] = useState<BranchOption[]>([]);
  const [activeBranchId, setActiveBranchIdState] = useState<string>("");
  const pathname = usePathname();
  const router = useRouter();

  const setActiveBranchId = useCallback((id: string) => {
    setActiveBranchIdState(id);
    try {
      if (id) localStorage.setItem("app.branch", id);
      else localStorage.removeItem("app.branch");
    } catch {
      // ignore
    }
  }, []);

  const loadAuxContext = useCallback(async () => {
    try {
      const [settings, brList] = await Promise.all([
        apiFetch<{ exchange_rate_khr: number }>("/settings/public"),
        apiFetch<BranchOption[]>("/settings/branches").catch(() => []),
      ]);
      if (settings?.exchange_rate_khr) {
        setExchangeRate(settings.exchange_rate_khr);
      }
      if (Array.isArray(brList)) {
        setBranches(brList);
      }
    } catch {
      // ignore
    }
  }, []);

  const refreshProfile = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch<UserProfile>("/auth/me");
      setUser(me);
      if (me.preferred_lang === "km" || me.preferred_lang === "en") {
        setLangState(me.preferred_lang);
      }
      await loadAuxContext();
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [loadAuxContext]);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("kso_admin_lang") || localStorage.getItem("app.lang");
      if (saved === "km" || saved === "en" || saved === "zh") {
        setLangState(saved);
        setCurrentLang(saved);
      }
      const savedBranch = localStorage.getItem("app.branch");
      if (savedBranch) setActiveBranchIdState(savedBranch);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    setCurrentLang(lang);
  }, [lang]);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  useEffect(() => {
    if (!loading && !user && !isPublicPath(pathname)) {
      router.replace("/login");
    }
  }, [loading, user, pathname, router]);

  const setLang = async (l: Lang) => {
    setLangState(l);
    setCurrentLang(l);
    try {
      localStorage.setItem("kso_admin_lang", l);
      localStorage.setItem("app.lang", l);
    } catch {
      // ignore
    }
    if (user) {
      try {
        await apiFetch("/auth/me/language", {
          method: "PATCH",
          body: JSON.stringify({ preferred_lang: l }),
        });
      } catch {
        // non-blocking
      }
    }
  };

  const tr = useCallback(
    (text: string, vars?: Record<string, string | number | null | undefined>) => translate(text, lang, vars),
    [lang]
  );

  const ts = useCallback((status: string) => tStatus(status, lang), [lang]);

  const can = useCallback(
    (module: string, action = "view"): boolean => {
      if (!user) return false;
      const mod = user.permissions?.[module];
      if (!mod) return false;
      if (mod.can_manage) return true;
      const key = `can_${action}`;
      return Boolean(mod[key]);
    },
    [user]
  );

  const login = async (username: string, password: string, totpCode?: string): Promise<boolean> => {
    const res = await apiFetch<{
      mfa_required?: boolean;
      access_token?: string;
      refresh_token?: string;
      user?: UserProfile;
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password, ...(totpCode ? { totp_code: totpCode } : {}) }),
    });
    if (res.mfa_required) {
      return true;
    }
    if (res.access_token && res.refresh_token && res.user) {
      setTokens(res.access_token, res.refresh_token);
      setUser(res.user);
      if (res.user.preferred_lang === "km" || res.user.preferred_lang === "en") {
        setLangState(res.user.preferred_lang);
      }
      await loadAuxContext();
      router.push("/");
    }
    return false;
  };

  const logout = async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token: localStorage.getItem("app_refresh_token") }) });
    } catch {
      // ignore
    }
    clearTokens();
    setUser(null);
    router.push("/login");
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        lang,
        setLang,
        exchangeRate,
        setExchangeRate,
        reloadBranches: loadAuxContext,
        branches,
        activeBranchId,
        setActiveBranchId,
        t: DICTIONARY[lang],
        tr,
        ts,
        can,
        login,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
