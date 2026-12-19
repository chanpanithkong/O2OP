"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Flame, MapPin, Moon, Phone, Mail, Store, Sun, Tag, Truck, User } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { LanguageSwitcher } from "@/components/language-switcher";
import { DashboardSkeleton } from "@/components/skeletons";
import { apiFetch } from "@/lib/api";

interface StorefrontData {
  operator: { name_en: string; name_km: string; phone: string; email: string; address: string; exchange_rate_khr: number };
  shops: {
    id: string;
    slug: string;
    name_en: string;
    name_km: string;
    outlets: { id: string; code: string; name_en: string; name_km: string; khan: string; modes: string[]; currency: string; zones: { code: string; name_en: string; fee: string; currency: string }[] }[];
  }[];
  trending: {
    product_id: string;
    sku_code: string;
    shop_slug: string;
    shop_name_en: string;
    title_en: string;
    title_km: string;
    category: string;
    price: string;
    currency: string;
    orders_count: number;
  }[];
  offers: {
    code: string;
    title_en: string;
    title_km: string;
    discount_type: string;
    discount_value: string;
    currency: string;
    min_order_amount: string;
    remaining_uses: number;
  }[];
}

export default function PublicStorefrontHome() {
  const { lang, setLang, tr } = useAuth();
  const [data, setData] = useState<StorefrontData | null>(null);
  const [err, setErr] = useState("");
  const [dark, setDark] = useState(false);
  const [estLat, setEstLat] = useState("11.565");
  const [estLng, setEstLng] = useState("104.925");
  const [estMsg, setEstMsg] = useState("");
  const [vCode, setVCode] = useState("WELCOME2000");
  const [vMsg, setVMsg] = useState("");

  const checkDelivery = async () => {
    const outletId = data?.shops?.[0]?.outlets?.[0]?.id;
    if (!outletId) return;
    try {
      const res = await apiFetch<{ eligible: boolean; zone_code?: string; fee?: string; currency?: string; fallback_mode?: string }>("/delivery/quotes", {
        method: "POST",
        body: JSON.stringify({ outlet_id: outletId, mode: "DELIVERY", latitude: Number(estLat), longitude: Number(estLng), merchandise_subtotal: "18000" }),
      });
      setEstMsg(res.eligible ? `${res.zone_code}: ${res.fee} ${res.currency}` : `${tr("Outside coverage")} (${res.fallback_mode || "PICKUP"})`);
    } catch (e) {
      setEstMsg(e instanceof Error ? e.message : tr("Quote error"));
    }
  };

  const checkVoucher = async () => {
    const shopId = data?.shops?.[0]?.id;
    if (!shopId) return;
    try {
      const res = await apiFetch<{ eligible: boolean; discount_amount?: string; currency?: string; reason?: string }>("/vouchers/validate", {
        method: "POST",
        body: JSON.stringify({ shop_id: shopId, code: vCode, merchandise_subtotal: "20000" }),
      });
      setVMsg(res.eligible ? `${tr("Eligible")}: -${res.discount_amount} ${res.currency}` : `${tr("Not eligible")}: ${res.reason || ""}`);
    } catch (e) {
      setVMsg(e instanceof Error ? e.message : tr("Validation error"));
    }
  };

  const toggleDark = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.dataset.theme = next ? "dark" : "light";
    try {
      localStorage.setItem("kso_web_theme", next ? "dark" : "light");
    } catch {}
  };

  useEffect(() => {
    apiFetch<StorefrontData>("/public/storefront")
      .then(setData)
      .catch((e) => setErr(e instanceof Error ? e.message : "Failed to load storefront"));
  }, []);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b border-border bg-background/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4">
          <Link href="/" className="flex items-center gap-2.5 whitespace-nowrap shrink-0">
            <span className="grid size-9 place-items-center rounded-xl bg-primary text-primary-foreground font-bold text-sm">KSO</span>
            <span className="font-semibold tracking-tight text-foreground khmer-safe">
              {lang === "km" ? data?.operator.name_km || "កំពុសប O2O" : data?.operator.name_en || "KampuShop O2O"}
            </span>
          </Link>
          <div className="flex items-center gap-2 shrink-0">
            <Link
              href="/account"
              className="inline-flex h-10 items-center gap-1.5 whitespace-nowrap rounded-full border border-border bg-card px-3.5 text-xs font-medium text-foreground hover:bg-muted/60"
            >
              <User className="size-3.5 text-primary" /> {tr("My Account")}
            </Link>
            <LanguageSwitcher lang={lang} onChange={setLang} />
            <button
              type="button"
              onClick={toggleDark}
              className="grid size-10 place-items-center rounded-full border border-border bg-card text-foreground hover:bg-muted/60"
              aria-label="Toggle theme"
            >
              {dark ? <Sun className="size-4" /> : <Moon className="size-4" />}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 space-y-10 px-4 py-8">
        {err && <div className="rounded-xl border border-danger/30 bg-danger-soft p-4 text-sm text-danger">{err}</div>}
        {!data && !err && <DashboardSkeleton />}

        {data && (
          <>
            <section className="rounded-2xl border border-border bg-card p-6 sm:p-8">
              <div className="max-w-2xl space-y-3">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-accent px-3 py-1 text-xs font-semibold text-primary">
                  <Store className="size-3.5" /> {tr("Live Local Commerce")} · {data.shops.length} {tr("Shops")}
                </span>
                <h1 className="text-2xl font-bold tracking-tight sm:text-3xl khmer-safe">
                  {tr("Order from Cambodian cafes & shops — table QR, pickup, or delivery")}
                </h1>
                <p className="text-sm text-muted-foreground khmer-safe">
                  {tr("Browse live menus, check delivery zone fees, apply vouchers, and pay with verified KHQR or at the counter.")}
                </p>
              </div>
            </section>

            {data.offers.length > 0 && (
              <section className="space-y-3">
                <h2 className="flex items-center gap-2 text-base font-semibold khmer-safe">
                  <Tag className="size-4 text-primary" /> {tr("Active Offers & Vouchers")}
                </h2>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {data.offers.map((o) => (
                    <div key={o.code} className="rounded-xl border border-border bg-card p-4 flex items-center justify-between gap-3">
                      <div className="space-y-1">
                        <span className="inline-block rounded-md bg-accent px-2 py-0.5 font-mono text-xs font-bold text-primary">{o.code}</span>
                        <p className="text-sm font-medium khmer-safe">{lang === "km" && o.title_km ? o.title_km : o.title_en}</p>
                        <p className="text-xs text-muted-foreground tabular-nums">Min {o.min_order_amount} {o.currency} · {o.remaining_uses} left</p>
                      </div>
                      <span className="font-mono text-sm font-bold text-success tabular-nums shrink-0">
                        -{o.discount_value} {o.discount_type === "PERCENT" ? "%" : o.currency}
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            )}

            <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-2xl border border-border bg-card p-5 space-y-3">
                <h2 className="flex items-center gap-2 text-sm font-semibold khmer-safe">
                  <Truck className="size-4 text-primary" /> {tr("Estimate Delivery Fee")}
                </h2>
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    value={estLat}
                    onChange={(e) => setEstLat(e.target.value)}
                    placeholder={tr("Latitude")}
                    className="h-9 w-28 rounded-lg border border-border bg-background px-2.5 text-xs font-mono"
                  />
                  <input
                    value={estLng}
                    onChange={(e) => setEstLng(e.target.value)}
                    placeholder={tr("Longitude")}
                    className="h-9 w-28 rounded-lg border border-border bg-background px-2.5 text-xs font-mono"
                  />
                  <button
                    type="button"
                    onClick={checkDelivery}
                    className="h-9 rounded-lg bg-primary px-3.5 text-xs font-semibold text-primary-foreground hover:bg-primary/90"
                  >
                    {tr("Check Fee")}
                  </button>
                </div>
                {estMsg && <p className="text-xs font-medium text-primary">{estMsg}</p>}
              </div>

              <div className="rounded-2xl border border-border bg-card p-5 space-y-3">
                <h2 className="flex items-center gap-2 text-sm font-semibold khmer-safe">
                  <Tag className="size-4 text-primary" /> {tr("Check Voucher Code")}
                </h2>
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    value={vCode}
                    onChange={(e) => setVCode(e.target.value)}
                    placeholder={tr("Voucher code")}
                    className="h-9 flex-1 min-w-36 rounded-lg border border-border bg-background px-2.5 text-xs font-mono uppercase"
                  />
                  <button
                    type="button"
                    onClick={checkVoucher}
                    className="h-9 rounded-lg bg-primary px-3.5 text-xs font-semibold text-primary-foreground hover:bg-primary/90"
                  >
                    {tr("Validate")}
                  </button>
                </div>
                {vMsg && <p className="text-xs font-medium text-success">{vMsg}</p>}
              </div>
            </section>

            <section className="space-y-3">
              <h2 className="flex items-center gap-2 text-base font-semibold khmer-safe">
                <Store className="size-4 text-primary" /> {tr("Published Shops & Branches")}
              </h2>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {data.shops.map((s) => (
                  <div key={s.id} className="rounded-2xl border border-border bg-card p-5 space-y-4">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <h3 className="text-base font-semibold khmer-safe">{lang === "km" && s.name_km ? s.name_km : s.name_en}</h3>
                        <p className="text-xs text-muted-foreground font-mono">/s/{s.slug}</p>
                      </div>
                      <Link
                        href={`/s/${s.slug}`}
                        className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3.5 text-xs font-semibold text-primary-foreground whitespace-nowrap hover:bg-primary/90"
                      >
                        {tr("Open Menu")} <ArrowRight className="size-3.5" />
                      </Link>
                    </div>
                    <div className="space-y-2">
                      {s.outlets.map((o) => (
                        <div key={o.id} className="rounded-xl border border-border bg-muted/30 p-3 text-xs space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium flex items-center gap-1.5 khmer-safe">
                              <MapPin className="size-3.5 text-primary" /> {o.code} · {lang === "km" && o.name_km ? o.name_km : o.name_en}
                            </span>
                            <span className="text-muted-foreground">{o.modes.join(" · ")}</span>
                          </div>
                          {o.zones.length > 0 && (
                            <div className="flex flex-wrap items-center gap-1.5 pt-1">
                              <Truck className="size-3 text-muted-foreground" />
                              {o.zones.map((z) => (
                                <span key={z.code} className="rounded-full bg-card border border-border px-2 py-0.5 font-mono text-[11px] tabular-nums">
                                  {z.code}: {z.fee} {z.currency}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {data.trending.length > 0 && (
              <section className="space-y-3">
                <h2 className="flex items-center gap-2 text-base font-semibold khmer-safe">
                  <Flame className="size-4 text-primary" /> {tr("Trending Menu Items")}
                </h2>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {data.trending.map((item) => (
                    <Link
                      key={item.product_id}
                      href={`/s/${item.shop_slug}`}
                      className="rounded-xl border border-border bg-card p-4 transition-colors hover:border-primary/50 space-y-2"
                    >
                      <span className="text-[11px] font-medium text-muted-foreground">{item.category} · {item.shop_name_en}</span>
                      <h3 className="text-sm font-semibold khmer-safe">{lang === "km" && item.title_km ? item.title_km : item.title_en}</h3>
                      <p className="font-mono text-sm font-bold text-primary tabular-nums">{item.price} {item.currency}</p>
                    </Link>
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </main>

      <footer className="border-t border-border bg-card/60 py-6 text-xs text-muted-foreground">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4">
          <span className="font-medium text-foreground khmer-safe">{data?.operator.name_en || "KampuShop O2O"}</span>
          <div className="flex flex-wrap items-center gap-4">
            <span className="flex items-center gap-1.5"><Phone className="size-3.5" /> {data?.operator.phone || "+855 23 000 000"}</span>
            <span className="flex items-center gap-1.5"><Mail className="size-3.5" /> {data?.operator.email || "support@kampushop.kh"}</span>
            <span>1 USD = {data?.operator.exchange_rate_khr ?? 4050} KHR</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
