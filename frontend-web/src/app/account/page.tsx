"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Gift, MapPin, Plus, Receipt, RotateCcw, ShoppingBag, Trash2, User } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { LanguageSwitcher } from "@/components/language-switcher";
import { apiFetch } from "@/lib/api";

interface CustomerOverview {
  buyer_ref: string;
  orders: {
    id: string;
    public_no: string;
    shop_slug: string;
    shop_name_en: string;
    shop_name_km: string;
    mode: string;
    fulfillment: string;
    pay_state: string;
    total: string;
    currency: string;
    placed_at: string;
    item_count: number;
  }[];
  wallets: {
    id: string;
    shop_id: string;
    shop_name_en: string;
    shop_name_km: string;
    available: number;
    held: number;
    debt: number;
  }[];
  point_events: { id: string; delta: number; reason: string; created_at: string }[];
  addresses: { id: string; latitude: number; longitude: number; landmark: string }[];
}

interface DigitalReceipt {
  order_no: string;
  currency: string;
  mode: string;
  pay_state: string;
  masked_tender: string;
  gross: string;
  discount: string;
  tax: string;
  total: string;
  placed_at: string;
  lines: { title_en: string; title_km: string; qty: string; net: string }[];
}

export default function CustomerAccountPage() {
  const { lang, setLang, tr } = useAuth();
  const [buyerRef, setBuyerRef] = useState<string>("buyer:loyal1");
  const [phone, setPhone] = useState("+85512345678");
  const [otpChallenge, setOtpChallenge] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [devCode, setDevCode] = useState("");

  const [tab, setTab] = useState<"orders" | "loyalty" | "addresses">("orders");
  const [data, setData] = useState<CustomerOverview | null>(null);
  const [msg, setMsg] = useState("");
  const [receipt, setReceipt] = useState<DigitalReceipt | null>(null);

  // Claim walk-in receipt
  const [claimCode, setClaimCode] = useState("");

  // Save delivery address
  const [lat, setLat] = useState("11.565");
  const [lng, setLng] = useState("104.925");
  const [landmark, setLandmark] = useState("");

  const loadOverview = useCallback(async (ref: string) => {
    if (!ref.trim()) return;
    try {
      const res = await apiFetch<CustomerOverview>(`/customer/overview?buyer_ref=${encodeURIComponent(ref.trim())}`);
      setData(res);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Failed to load account"));
    }
  }, [tr]);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("kso_web_buyer_ref");
      if (saved) {
        setBuyerRef(saved);
        loadOverview(saved);
        return;
      }
    } catch {}
    loadOverview("buyer:loyal1");
  }, [loadOverview]);

  const sendOtp = async () => {
    setMsg("");
    try {
      const res = await apiFetch<{ challenge_id: string; dev_code?: string }>("/auth/otp", {
        method: "POST",
        body: JSON.stringify({ phone: phone.trim(), purpose: "SIGN_IN" }),
      });
      setOtpChallenge(res.challenge_id);
      if (res.dev_code) setDevCode(res.dev_code);
      setMsg(tr("Verification code sent"));
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not send code"));
    }
  };

  const verifyOtp = async () => {
    setMsg("");
    try {
      const res = await apiFetch<{ subject_id?: string; identity_id?: string }>("/auth/verify", {
        method: "POST",
        body: JSON.stringify({ challenge_id: otpChallenge, code: otpCode.trim() }),
      });
      const nextRef = `buyer:${res.subject_id || res.identity_id || phone.replace(/\D/g, "")}`;
      setBuyerRef(nextRef);
      try {
        localStorage.setItem("kso_web_buyer_ref", nextRef);
      } catch {}
      setOtpChallenge("");
      setOtpCode("");
      setDevCode("");
      setMsg(tr("Phone verified and signed in"));
      await loadOverview(nextRef);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Verification failed"));
    }
  };

  const redeemClaim = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      const res = await apiFetch<{ points_awarded: number }>("/receipt-claims/redeem", {
        method: "POST",
        body: JSON.stringify({ claim_code: claimCode.trim(), buyer_ref: buyerRef }),
      });
      setClaimCode("");
      setMsg(`${tr("Points awarded")}: +${res.points_awarded}`);
      await loadOverview(buyerRef);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not redeem receipt"));
    }
  };

  const saveAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await apiFetch("/customer/addresses", {
        method: "POST",
        body: JSON.stringify({ buyer_ref: buyerRef, latitude: Number(lat), longitude: Number(lng), landmark: landmark.trim() }),
      });
      setLandmark("");
      setMsg(tr("Delivery address saved"));
      await loadOverview(buyerRef);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not save address"));
    }
  };

  const deleteAddress = async (id: string) => {
    try {
      await apiFetch(`/customer/addresses/${id}?buyer_ref=${encodeURIComponent(buyerRef)}`, { method: "DELETE" });
      await loadOverview(buyerRef);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not delete address"));
    }
  };

  const openReceipt = async (orderId: string) => {
    try {
      const res = await apiFetch<DigitalReceipt>(`/orders/${orderId}/receipt?buyer_ref=${encodeURIComponent(buyerRef)}`);
      setReceipt(res);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not load receipt"));
    }
  };

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b border-border bg-background/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between gap-3 px-4">
          <Link href="/" className="inline-flex items-center gap-2 text-sm font-semibold text-foreground hover:text-primary whitespace-nowrap">
            <ArrowLeft className="size-4" /> {tr("Back to Storefront")}
          </Link>
          <LanguageSwitcher lang={lang} onChange={setLang} />
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 space-y-6 px-4 py-6">
        <div className="rounded-2xl border border-border bg-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="grid size-10 place-items-center rounded-xl bg-accent text-primary">
                <User className="size-5" />
              </span>
              <div>
                <h1 className="text-lg font-bold khmer-safe">{tr("My Account")}</h1>
                <p className="text-xs text-muted-foreground font-mono">{buyerRef}</p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder={tr("Phone (+855...)")}
                className="h-9 w-40 rounded-lg border border-border bg-background px-2.5 text-xs font-mono"
              />
              <button type="button" onClick={sendOtp} className="h-9 rounded-lg bg-primary px-3 text-xs font-semibold text-primary-foreground hover:bg-primary/90 whitespace-nowrap">
                {tr("Verify Phone")}
              </button>
            </div>
          </div>

          {otpChallenge && (
            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-muted/30 p-3 text-xs">
              <input
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value)}
                placeholder={tr("6-digit code")}
                className="h-8 w-32 rounded-lg border border-border bg-background px-2.5 font-mono"
              />
              <button type="button" onClick={verifyOtp} className="h-8 rounded-lg bg-primary px-3 font-semibold text-primary-foreground">
                {tr("Confirm OTP")}
              </button>
              {devCode && <span className="font-mono text-primary">{tr("Development code")}: {devCode}</span>}
            </div>
          )}

          {msg && <div className="rounded-xl border border-border bg-muted/40 px-3.5 py-2 text-xs font-medium">{msg}</div>}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: "orders", label: tr("My Orders"), icon: ShoppingBag },
            { id: "loyalty", label: tr("Loyalty & Claims"), icon: Gift },
            { id: "addresses", label: tr("Saved Addresses"), icon: MapPin },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id as "orders" | "loyalty" | "addresses")}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors ${
                tab === id ? "bg-primary text-primary-foreground" : "border border-border bg-card text-muted-foreground hover:text-foreground"
              }`}
            >
              <Icon className="size-3.5" /> {label}
            </button>
          ))}
        </div>

        {tab === "orders" && (
          <div className="space-y-3">
            {(data?.orders ?? []).map((o) => (
              <div key={o.id} className="rounded-2xl border border-border bg-card p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold">{o.public_no}</span>
                    <span className="rounded-full bg-accent px-2 py-0.5 text-[11px] font-medium text-primary">{o.fulfillment}</span>
                    <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">{o.mode}</span>
                  </div>
                  <p className="text-xs text-muted-foreground khmer-safe">
                    {lang === "km" && o.shop_name_km ? o.shop_name_km : o.shop_name_en} · {o.item_count} {tr("items")}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-bold tabular-nums">{o.total} {o.currency}</span>
                  <button
                    type="button"
                    onClick={() => openReceipt(o.id)}
                    className="inline-flex h-8 items-center gap-1 rounded-lg border border-border bg-background px-2.5 text-xs font-medium hover:bg-muted"
                  >
                    <Receipt className="size-3.5" /> {tr("Receipt")}
                  </button>
                  {o.shop_slug && (
                    <Link
                      href={`/s/${o.shop_slug}`}
                      className="inline-flex h-8 items-center gap-1 rounded-lg bg-primary px-2.5 text-xs font-semibold text-primary-foreground hover:bg-primary/90"
                    >
                      <RotateCcw className="size-3.5" /> {tr("Reorder")}
                    </Link>
                  )}
                </div>
              </div>
            ))}
            {(data?.orders ?? []).length === 0 && (
              <div className="rounded-2xl border border-border bg-card p-8 text-center text-sm text-muted-foreground khmer-safe">
                {tr("No orders yet")}
              </div>
            )}
          </div>
        )}

        {tab === "loyalty" && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-border bg-card p-5 space-y-3">
              <h2 className="text-sm font-semibold khmer-safe">{tr("My Point Wallets")}</h2>
              {(data?.wallets ?? []).map((w) => (
                <div key={w.id} className="rounded-xl border border-border bg-muted/30 p-3.5 flex items-center justify-between">
                  <span className="text-sm font-medium khmer-safe">{lang === "km" && w.shop_name_km ? w.shop_name_km : w.shop_name_en || "Shop Wallet"}</span>
                  <span className="font-mono text-base font-bold text-success tabular-nums">{w.available} pts</span>
                </div>
              ))}
              {(data?.wallets ?? []).length === 0 && <p className="text-xs text-muted-foreground">{tr("No records found")}</p>}
            </div>

            <form onSubmit={redeemClaim} className="rounded-2xl border border-border bg-card p-5 space-y-3">
              <h2 className="text-sm font-semibold khmer-safe">{tr("Claim Walk-In Receipt")}</h2>
              <p className="text-xs text-muted-foreground khmer-safe">{tr("Enter the claim code printed on your counter receipt to earn loyalty points.")}</p>
              <div className="flex items-center gap-2">
                <input
                  required
                  value={claimCode}
                  onChange={(e) => setClaimCode(e.target.value)}
                  placeholder={tr("Claim code (CLM-...)")}
                  className="h-9 flex-1 rounded-lg border border-border bg-background px-3 text-xs font-mono uppercase"
                />
                <button type="submit" className="h-9 rounded-lg bg-primary px-3.5 text-xs font-semibold text-primary-foreground">
                  {tr("Redeem")}
                </button>
              </div>
            </form>
          </div>
        )}

        {tab === "addresses" && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-border bg-card p-5 space-y-3">
              <h2 className="text-sm font-semibold khmer-safe">{tr("Saved Delivery Pins")}</h2>
              {(data?.addresses ?? []).map((a) => (
                <div key={a.id} className="rounded-xl border border-border bg-muted/30 p-3 flex items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium khmer-safe">{a.landmark}</p>
                    <p className="font-mono text-[11px] text-muted-foreground">{a.latitude}, {a.longitude}</p>
                  </div>
                  <button type="button" onClick={() => deleteAddress(a.id)} className="rounded-lg p-1.5 text-muted-foreground hover:bg-muted hover:text-danger" aria-label="Delete">
                    <Trash2 className="size-4" />
                  </button>
                </div>
              ))}
              {(data?.addresses ?? []).length === 0 && <p className="text-xs text-muted-foreground">{tr("No saved addresses yet")}</p>}
            </div>

            <form onSubmit={saveAddress} className="rounded-2xl border border-border bg-card p-5 space-y-3">
              <h2 className="text-sm font-semibold khmer-safe">{tr("Save New Delivery Pin")}</h2>
              <div className="grid grid-cols-2 gap-2">
                <input required value={lat} onChange={(e) => setLat(e.target.value)} placeholder={tr("Latitude")} className="h-9 rounded-lg border border-border bg-background px-2.5 text-xs font-mono" />
                <input required value={lng} onChange={(e) => setLng(e.target.value)} placeholder={tr("Longitude")} className="h-9 rounded-lg border border-border bg-background px-2.5 text-xs font-mono" />
              </div>
              <input required value={landmark} onChange={(e) => setLandmark(e.target.value)} placeholder={tr("Delivery landmark")} className="h-9 w-full rounded-lg border border-border bg-background px-3 text-xs" />
              <button type="submit" className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3.5 text-xs font-semibold text-primary-foreground">
                <Plus className="size-3.5" /> {tr("Save Address")}
              </button>
            </form>
          </div>
        )}

        {receipt && (
          <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4">
            <div className="w-full max-w-md rounded-2xl border border-border bg-card p-5 space-y-3 shadow-xl">
              <div className="flex items-center justify-between">
                <h3 className="font-mono text-sm font-bold">{tr("Receipt")} #{receipt.order_no}</h3>
                <button type="button" onClick={() => setReceipt(null)} className="text-xs text-muted-foreground hover:text-foreground">{tr("Close (Esc)")}</button>
              </div>
              <div className="divide-y divide-border text-xs">
                {receipt.lines.map((l, i) => (
                  <div key={i} className="flex justify-between py-1.5">
                    <span className="khmer-safe">{l.qty} × {lang === "km" && l.title_km ? l.title_km : l.title_en}</span>
                    <span className="font-mono tabular-nums">{l.net} {receipt.currency}</span>
                  </div>
                ))}
              </div>
              <div className="border-t border-border pt-2 flex justify-between text-sm font-bold font-mono tabular-nums">
                <span>{tr("Total")}</span>
                <span>{receipt.total} {receipt.currency}</span>
              </div>
              <p className="text-[11px] text-muted-foreground">{receipt.masked_tender} · {receipt.pay_state}</p>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
