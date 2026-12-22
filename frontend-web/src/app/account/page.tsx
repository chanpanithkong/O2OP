"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Gift, MapPin, Plus, Receipt, RotateCcw, ShoppingBag, Trash2, User } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { LanguageSwitcher } from "@/components/language-switcher";
import { ReceiptSlip } from "@/components/kso";
import { Modal } from "@/components/ui";
import { type ReceiptData, buyerFetch, clearBuyer, json, setBuyer } from "@/lib/kso";

interface CustomerOverview {
  verified: boolean;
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

export default function CustomerAccountPage() {
  const { lang, setLang, tr } = useAuth();
  const [phone, setPhone] = useState("");
  const [otpChallenge, setOtpChallenge] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [devCode, setDevCode] = useState("");

  const [tab, setTab] = useState<"orders" | "loyalty" | "addresses">("orders");
  const [data, setData] = useState<CustomerOverview | null>(null);
  const [msg, setMsg] = useState("");
  const [receipt, setReceipt] = useState<ReceiptData | null>(null);

  // Claim walk-in receipt
  const [claimCode, setClaimCode] = useState("");

  // Save delivery address
  const [lat, setLat] = useState("11.565");
  const [lng, setLng] = useState("104.925");
  const [landmark, setLandmark] = useState("");

  const loadOverview = useCallback(async () => {
    try {
      setData(await buyerFetch<CustomerOverview>("/customer/overview"));
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Failed to load account"));
    }
  }, [tr]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const sendOtp = async () => {
    setMsg("");
    try {
      const res = await buyerFetch<{ challenge_id: string; dev_code?: string }>("/auth/otp", json("POST", { phone: phone.trim(), purpose: "LOGIN" }));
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
      const res = await buyerFetch<{ access_token: string; refresh_token: string }>("/auth/verify", json("POST", { challenge_id: otpChallenge, code: otpCode.trim() }));
      setBuyer(res.access_token, res.refresh_token);
      setOtpChallenge("");
      setOtpCode("");
      setDevCode("");
      setMsg(tr("Phone verified and signed in"));
      await loadOverview();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Verification failed"));
    }
  };

  const signOut = async () => {
    setMsg("");
    try {
      const me = await buyerFetch<{ session_id: string | null }>("/auth/buyer/me");
      if (me.session_id) await buyerFetch(`/sessions/${me.session_id}/revoke`, json("POST"));
    } catch {
      // the local session is cleared either way
    }
    clearBuyer();
    setData(null);
    await loadOverview();
  };

  const redeemClaim = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      const res = await buyerFetch<{ points_awarded: number }>("/receipt-claims/redeem", json("POST", { claim_code: claimCode.trim() }));
      setClaimCode("");
      setMsg(`${tr("Points awarded")}: +${res.points_awarded}`);
      await loadOverview();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not redeem receipt"));
    }
  };

  const saveAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await buyerFetch("/customer/addresses", json("POST", { latitude: Number(lat), longitude: Number(lng), landmark: landmark.trim() }));
      setLandmark("");
      setMsg(tr("Delivery address saved"));
      await loadOverview();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not save address"));
    }
  };

  const deleteAddress = async (id: string) => {
    try {
      await buyerFetch(`/customer/addresses/${id}`, { method: "DELETE" });
      await loadOverview();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not delete address"));
    }
  };

  const openReceipt = async (orderId: string) => {
    try {
      setReceipt(await buyerFetch<ReceiptData>(`/orders/${orderId}/receipt`));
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
                <p className="text-xs text-muted-foreground khmer-safe">{data?.verified ? tr("Verified customer") : tr("Guest")}</p>
              </div>
            </div>
            {data?.verified ? (
              <button type="button" onClick={signOut} className="h-9 rounded-lg border border-border bg-background px-3 text-xs font-semibold hover:bg-muted whitespace-nowrap">
                {tr("Sign Out")}
              </button>
            ) : (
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
            )}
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
                <button type="submit" disabled={!data?.verified} className="h-9 rounded-lg bg-primary px-3.5 text-xs font-semibold text-primary-foreground disabled:opacity-50">
                  {tr("Redeem")}
                </button>
              </div>
              {data && !data.verified && <p className="text-xs text-muted-foreground khmer-safe">{tr("Verify your phone to redeem a receipt")}</p>}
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
          <Modal open onClose={() => setReceipt(null)} title="Receipt" maxWidth="max-w-sm">
            <ReceiptSlip r={receipt} />
          </Modal>
        )}
      </main>
    </div>
  );
}
