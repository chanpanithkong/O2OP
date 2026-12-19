"use client";

import React from "react";
import { Send, Store } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { LanguageSwitcher } from "@/components/language-switcher";
import { useTelegramMiniApp } from "@/components/telegram-miniapp-provider";

/** Frame of every page a customer sees: shop name, language, nothing from the console. */
export function PublicShell({ name, sub, accent, actions, children }: { name: string; sub?: string; accent?: string | null; actions?: React.ReactNode; children: React.ReactNode }) {
  const { lang, setLang } = useAuth();
  const { isTelegram, tgUser } = useTelegramMiniApp();
  return (
    <div className="min-h-screen bg-background pb-28">
      <header className="sticky top-0 z-30 border-b border-border bg-card/95 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl text-white" style={{ background: accent || "#0f766e" }}><Store className="size-5" /></span>
          <div className="min-w-0 flex-1">
            <p className="truncate font-semibold khmer-safe">{name}</p>
            {sub && <p className="truncate text-xs text-muted-foreground khmer-safe">{sub}</p>}
          </div>
          {isTelegram && (
            <span className="inline-flex items-center gap-1 rounded-full bg-sky-500/15 px-2.5 py-1 text-xs font-medium text-sky-700 dark:text-sky-300">
              <Send className="size-3" />
              {tgUser?.first_name || "Telegram"}
            </span>
          )}
          {actions}
          <LanguageSwitcher lang={lang} onChange={setLang} />
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-5">{children}</main>
    </div>
  );
}
