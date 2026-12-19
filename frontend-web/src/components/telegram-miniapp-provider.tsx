"use client";

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { buyerFetch, json, setBuyer } from "@/lib/kso";

export interface TelegramWebAppUser {
  id: number;
  first_name: string;
  last_name?: string;
  username?: string;
  language_code?: string;
}

interface TelegramWebApp {
  initData: string;
  initDataUnsafe?: {
    user?: TelegramWebAppUser;
    start_param?: string;
  };
  platform?: string;
  colorScheme?: "light" | "dark";
  ready: () => void;
  expand: () => void;
  HapticFeedback?: {
    impactOccurred?: (style: "light" | "medium" | "heavy" | "rigid" | "soft") => void;
    notificationOccurred?: (type: "error" | "success" | "warning") => void;
  };
  BackButton?: {
    show: () => void;
    hide: () => void;
    onClick: (cb: () => void) => void;
    offClick: (cb: () => void) => void;
  };
}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: TelegramWebApp;
    };
  }
}

interface TelegramMiniAppContextValue {
  isTelegram: boolean;
  tgUser: TelegramWebAppUser | null;
  tgAuthenticated: boolean;
  haptic: (kind?: "light" | "medium" | "success" | "error") => void;
}

const TelegramMiniAppContext = createContext<TelegramMiniAppContextValue>({
  isTelegram: false,
  tgUser: null,
  tgAuthenticated: false,
  haptic: () => {},
});

export function TelegramMiniAppProvider({ children }: { children: React.ReactNode }) {
  const [isTelegram, setIsTelegram] = useState(false);
  const [tgUser, setTgUser] = useState<TelegramWebAppUser | null>(null);
  const [tgAuthenticated, setTgAuthenticated] = useState(false);
  const deepLinkedRef = useRef(false);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (typeof window === "undefined") return;
    const tg = window.Telegram?.WebApp;
    if (!tg || (!tg.initData && (!tg.platform || tg.platform === "unknown"))) {
      return;
    }

    setIsTelegram(true);
    try {
      tg.ready();
      tg.expand();
    } catch {
      // non-blocking outside Telegram container
    }

    if (tg.initDataUnsafe?.user) {
      setTgUser(tg.initDataUnsafe.user);
    }

    // Sync Telegram theme if user has not explicitly chosen one
    try {
      if (!localStorage.getItem("kso_web_theme") && tg.colorScheme) {
        document.documentElement.dataset.theme = tg.colorScheme === "dark" ? "dark" : "light";
      }
    } catch {
      // ignore
    }

    // Handle Telegram deep link startapp parameter once (s_<slug>, q_<token>, account)
    const startParam = tg.initDataUnsafe?.start_param;
    if (startParam && !deepLinkedRef.current) {
      deepLinkedRef.current = true;
      if (startParam.startsWith("s_") && startParam.length > 2) {
        router.replace(`/s/${encodeURIComponent(startParam.slice(2))}`);
      } else if (startParam.startsWith("q_") && startParam.length > 2) {
        router.replace(`/q/${encodeURIComponent(startParam.slice(2))}`);
      } else if (startParam === "account") {
        router.replace("/account");
      }
    }

    // Auto-authenticate buyer session with server-verified HMAC-SHA256 initData
    if (tg.initData) {
      const existing = localStorage.getItem("kso.buyer");
      if (existing) {
        setTgAuthenticated(true);
      } else {
        buyerFetch<{ access_token: string; refresh_token: string }>("/auth/telegram", json("POST", { init_data: tg.initData }))
          .then((res) => {
            setBuyer(res.access_token, res.refresh_token);
            setTgAuthenticated(true);
          })
          .catch(() => {
            // Keep storefront usable as guest if bot token is not yet configured on server
          });
      }
    }
  }, [router]);

  // Wire Telegram native BackButton when navigated away from storefront home
  useEffect(() => {
    if (!isTelegram || typeof window === "undefined") return;
    const backBtn = window.Telegram?.WebApp?.BackButton;
    if (!backBtn) return;
    const goBack = () => router.back();
    if (pathname && pathname !== "/") {
      backBtn.show();
      backBtn.onClick(goBack);
      return () => {
        backBtn.offClick(goBack);
      };
    }
    backBtn.hide();
    return undefined;
  }, [isTelegram, pathname, router]);

  const haptic = useCallback((kind: "light" | "medium" | "success" | "error" = "light") => {
    const hf = typeof window !== "undefined" ? window.Telegram?.WebApp?.HapticFeedback : undefined;
    if (!hf) return;
    if (kind === "success" || kind === "error") {
      hf.notificationOccurred?.(kind);
    } else {
      hf.impactOccurred?.(kind);
    }
  }, []);

  return (
    <TelegramMiniAppContext.Provider value={{ isTelegram, tgUser, tgAuthenticated, haptic }}>
      {children}
    </TelegramMiniAppContext.Provider>
  );
}

export function useTelegramMiniApp() {
  return useContext(TelegramMiniAppContext);
}
