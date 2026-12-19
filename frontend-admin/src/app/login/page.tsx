"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, ShieldCheck, LockKeyhole, Calculator, Boxes, ScrollText, Loader2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button, Input } from "@/components/ui";
import { apiFetch } from "@/lib/api";

// Demo accounts shown on the login page — keep in sync with backend app/services/seed.py SEED_USERS.
const DEMO_ACCOUNTS = [
  { label: "Merchant Owner", role: "Whole shop", u: "owner", p: "Owner@2026!" },
  { label: "Cashier", role: "Branch PP01", u: "cashier", p: "Cashier@2026!" },
  { label: "Kitchen / Packing", role: "Branch PP01", u: "kitchen", p: "Kitchen@2026!" },
  { label: "Finance Officer", role: "Whole shop", u: "finance", p: "Finance@2026!" },
  { label: "Super Admin", role: "Platform", u: "admin", p: "Admin@2026!" },
  // __DEMO_ACCOUNTS__
];

// Feature highlights on the login hero — rewrite from the SRS "Product Functions Summary" (Section 6.2).
const FEATURES = [
  { icon: ShieldCheck, title: "Order from the table", text: "Guests scan the code on their table and the order reaches the right kitchen station." },
  { icon: Calculator, title: "KHQR checked with the bank", text: "An order is paid only after the bank confirms amount, currency and account." },
  { icon: Boxes, title: "One stock for shop and web", text: "Counter sales and online orders share the same shelf, so nothing is sold twice." },
  { icon: ScrollText, title: "Drawers that add up", text: "Blind counts, a second person for approval and a record of every change." },
];

export default function LoginPage() {
  const { login, lang, setLang, tr } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [mfaRequired, setMfaRequired] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [demo, setDemo] = useState(false);
  useEffect(() => {
    // Demo accounts exist only on a development server, which says so itself.
    apiFetch<{ demo?: boolean }>("/auth/options").then((s) => setDemo(Boolean(s.demo))).catch(() => undefined);
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const needsMfa = await login(username, password, mfaRequired ? totpCode : undefined);
      if (needsMfa) {
        setMfaRequired(true);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-[linear-gradient(150deg,oklch(0.3_0.06_175),oklch(0.22_0.045_195))] p-12 text-white lg:flex lg:flex-col">
        <div aria-hidden className="absolute -top-24 -left-24 size-96 rounded-full bg-[oklch(0.6_0.12_165)] opacity-25 blur-3xl" />
        <div aria-hidden className="absolute -right-20 bottom-0 size-80 rounded-full bg-[oklch(0.75_0.13_80)] opacity-20 blur-3xl" />
        <div aria-hidden className="absolute inset-0 bg-[radial-gradient(circle_at_1px_1px,rgb(255_255_255/0.06)_1px,transparent_0)] [background-size:22px_22px]" />

        <div className="relative flex items-center gap-3">
          <span className="relative grid size-10 place-items-center rounded-xl bg-white/12 ring-1 ring-white/20 backdrop-blur">
            <Building2 className="size-5" />
            <span className="absolute -right-0.5 -bottom-0.5 size-3 rounded-full border-2 border-[oklch(0.28_0.055_180)] bg-[oklch(0.78_0.13_80)]" />
          </span>
          <div>
            <p className="font-semibold tracking-tight">KSO</p>
            <p className="text-xs text-white/60 khmer-safe">{tr("KampuShop O2O")}</p>
          </div>
        </div>

        <div className="relative mt-auto max-w-lg">
          <h2 className="text-3xl leading-tight font-semibold tracking-tight khmer-safe">
            {tr("One stock ledger, one order history, from table QR to till.")}
          </h2>
          <ul className="mt-8 grid gap-5">
            {FEATURES.map((f) => (
              <li key={f.title} className="flex gap-3">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
                  <f.icon className="size-4" />
                </span>
                <span>
                  <span className="block text-sm font-medium khmer-safe">{tr(f.title)}</span>
                  <span className="block text-sm text-white/65 khmer-safe">{tr(f.text)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative mt-12 text-xs text-white/45 khmer-safe">
          ICTBMC-KSO-SRS-2026-001
        </p>
      </aside>

      <main className="flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-sm">
          <div className="mb-6 flex justify-end gap-1 text-xs">
            {(["en", "km"] as const).map((l) => (
              <button
                key={l}
                type="button"
                onClick={() => setLang(l)}
                aria-pressed={lang === l}
                className={`cursor-pointer rounded-full border px-3 py-1 transition-colors ${
                  lang === l
                    ? "border-primary bg-primary/10 text-primary font-medium"
                    : "border-border text-muted-foreground hover:text-foreground"
                }`}
              >
                {l === "en" ? "English" : "ខ្មែរ"}
              </button>
            ))}
          </div>

          <div className="mb-8 lg:hidden">
            <p className="text-lg font-semibold">KSO</p>
            <p className="text-sm text-muted-foreground khmer-safe">{tr("KampuShop O2O")}</p>
          </div>

          <h1 className="text-2xl font-semibold tracking-tight text-foreground khmer-safe">{tr("Welcome back")}</h1>
          <p className="mt-1 mb-7 text-sm text-muted-foreground khmer-safe">{tr("Sign in with your staff account to continue.")}</p>

          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="rounded-lg border border-danger/20 bg-danger-soft/70 px-3.5 py-2.5 text-sm text-danger">
                {error}
              </div>
            )}
            <div className="grid gap-1.5">
              <label className="text-sm font-medium khmer-safe">{tr("Username")}</label>
              <Input
                className="h-10"
                autoComplete="username"
                autoFocus
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
              />
            </div>
            <div className="grid gap-1.5">
              <div className="flex items-center justify-between">
                <label className="text-sm font-medium khmer-safe">{tr("Password")}</label>
                <Link href="/reset-password" className="text-xs font-medium text-primary hover:underline khmer-safe">
                  {tr("Forgot password?")}
                </Link>
              </div>
              <Input
                className="h-10"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            {mfaRequired && (
              <div className="grid gap-1.5">
                <label className="text-sm font-medium khmer-safe">{tr("Authenticator Code (6 digits)")}</label>
                <Input
                  className="h-10 font-mono tracking-widest"
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="123456"
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  required
                />
              </div>
            )}
            <Button type="submit" className="h-10 w-full khmer-safe" disabled={submitting}>
              {submitting ? <Loader2 className="size-4 animate-spin" /> : <LockKeyhole className="size-4" />}
              {tr("Sign in")}
            </Button>
          </form>

          <p className="mt-4 text-sm text-muted-foreground khmer-safe">
            {tr("New shop owner?")}{" "}
            <Link href="/signup" className="font-medium text-primary hover:underline">{tr("Open a shop")}</Link>
          </p>

          {demo && <div className="mt-6 border-t border-border pt-4">
            <p className="mb-2.5 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase khmer-safe">
              {tr("Quick Staff Credentials")}
            </p>
            <div className="grid grid-cols-2 gap-1.5">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.u}
                  type="button"
                  onClick={() => {
                    setUsername(acc.u);
                    setPassword(acc.p);
                  }}
                  className={`cursor-pointer rounded-lg border px-2.5 py-1.5 text-left transition-colors ${
                    username === acc.u
                      ? "border-primary/40 bg-accent text-accent-foreground"
                      : "border-border bg-card text-foreground hover:bg-muted/50"
                  }`}
                >
                  <div className="text-xs font-medium khmer-safe">{tr(acc.label)}</div>
                  <div className="text-[10.5px] text-muted-foreground khmer-safe">{tr(acc.role)}</div>
                </button>
              ))}
            </div>
          </div>}

          <p className="mt-6 border-t border-border pt-4 text-xs text-muted-foreground khmer-safe">
            {tr("Authorised staff only. Sign-in activity, failed attempts and lockouts are audited.")}
          </p>
        </div>
      </main>
    </div>
  );
}
