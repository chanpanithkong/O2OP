"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, useRun } from "@/components/kso";
import { PublicShell } from "@/components/public-shell";
import { Button, Card, Input } from "@/components/ui";
import { buyerFetch, json } from "@/lib/kso";

/** A shop owner proves a phone number, then gets a console account and can apply for a shop. */
export default function SignupPage() {
  const { tr, login } = useAuth();
  const [v, setV] = useState({ phone: "", code: "", username: "", email: "", full_name_en: "", full_name_km: "", password: "" });
  const [c, setC] = useState<{ challenge_id: string; dev_code?: string } | null>(null);
  const { busy, error, run } = useRun();
  const field = (name: keyof typeof v, label: string, type = "text", required = true) => (
    <label className="grid gap-1.5 text-sm font-medium khmer-safe">
      {tr(label)}
      <Input type={type} required={required} value={v[name]} autoComplete={name === "password" ? "new-password" : undefined} onChange={(e) => setV({ ...v, [name]: e.target.value })} />
    </label>
  );
  return (
    <PublicShell name="KampuShop" sub={tr("Open a shop")}>
      <Card className="mx-auto max-w-md p-6">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void run(async () => {
              if (!c) return setC(await buyerFetch("/auth/otp", json("POST", { phone: v.phone, purpose: "OWNER_SIGNUP" })));
              await buyerFetch("/auth/register-owner", json("POST", { challenge_id: c.challenge_id, code: v.code, username: v.username, email: v.email, password: v.password, full_name_en: v.full_name_en, full_name_km: v.full_name_km || null }));
              await login(v.username, v.password);
            });
          }}
        >
          <h1 className="text-lg font-semibold khmer-safe">{tr(c ? "Create your account" : "Confirm your phone number")}</h1>
          {!c ? field("phone", "Phone", "tel") : (
            <>
              {field("code", "6-digit code")}
              {c.dev_code && <p className="text-xs text-warning">{tr("Development code")}: <b>{c.dev_code}</b></p>}
              {field("full_name_en", "Full Name (EN)")}
              {field("full_name_km", "Full Name (KM)", "text", false)}
              {field("username", "Username")}
              {field("email", "E-mail", "email")}
              {field("password", "Password", "password")}
              <p className="text-xs text-muted-foreground khmer-safe">{tr("At least 8 characters with a capital letter, a number and a symbol")}</p>
            </>
          )}
          <ErrorNote>{error}</ErrorNote>
          <Button type="submit" size="lg" className="w-full" disabled={busy}>{tr(c ? "Create account" : "Send code")}</Button>
          <p className="text-center text-sm"><Link href="/login" className="text-primary hover:underline khmer-safe">{tr("I already have an account")}</Link></p>
        </form>
      </Card>
    </PublicShell>
  );
}
