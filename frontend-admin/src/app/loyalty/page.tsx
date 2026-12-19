"use client";

import React, { useState } from "react";
import { Clock, Gift, Plus, Sparkles, Ticket } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, Button, Card, Input, Modal, PageHeader, Section, Select } from "@/components/ui";
import { apiFetch } from "@/lib/api";

interface WalletRow {
  id: string;
  buyer_ref: string;
  available: number;
  held: number;
  debt: number;
}

interface VoucherRow {
  id: string;
  shop_id: string;
  code: string;
  title_en: string;
  title_km: string;
  discount_type: string;
  discount_value: string;
  currency: string;
  min_order_amount: string;
  max_uses: number;
  used_count: number;
  remaining_uses: number;
  exclude_delivery: boolean;
  exclusive: boolean;
  active: boolean;
}

interface BundleRow {
  id: string;
  code: string;
  title_en: string;
  title_km: string;
  items_summary: string;
  bundle_price: string;
  regular_price: string;
  savings: string;
  currency: string;
  start_hour: number;
  end_hour: number;
  active: boolean;
  active_now: boolean;
}

export default function LoyaltyPage() {
  const { tr, can, branches } = useAuth();
  const wallets = useData<WalletRow[]>("/wallets", 30000);
  const vouchers = useData<VoucherRow[]>("/vouchers", 30000);
  const bundles = useData<BundleRow[]>("/promotions/bundles", 30000);

  const [msg, setMsg] = useState("");
  const [vOpen, setVOpen] = useState(false);
  const [bOpen, setBOpen] = useState(false);
  const [bCode, setBCode] = useState("COMBO-10K");
  const [bTitleEn, setBTitleEn] = useState("Latte + Cake Combo");
  const [bItems, setBItems] = useState("1x Iced Latte + 1x Palm Sugar Cake");
  const [bPrice, setBPrice] = useState("10000");
  const [bReg, setBReg] = useState("12000");
  const [bStart, setBStart] = useState("6");
  const [bEnd, setBEnd] = useState("24");
  const [code, setCode] = useState("SAVE3000");
  const [titleEn, setTitleEn] = useState("KHR 3,000 Off");
  const [titleKm, setTitleKm] = useState("បញ្ចុះតម្លៃ ៣,០០០ រៀល");
  const [dtype, setDtype] = useState("FIXED");
  const [dval, setDval] = useState("3000");
  const [minSpend, setMinSpend] = useState("15000");
  const [maxUses, setMaxUses] = useState("100");

  const shopId = branches[0]?.shop_id || vouchers.data?.[0]?.shop_id || "";

  const createVoucher = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shopId) return;
    setMsg("");
    try {
      await apiFetch("/vouchers", {
        method: "POST",
        body: JSON.stringify({
          shop_id: shopId,
          code,
          title_en: titleEn,
          title_km: titleKm,
          discount_type: dtype,
          discount_value: dval,
          currency: "KHR",
          min_order_amount: minSpend,
          max_uses: Number(maxUses),
          exclude_delivery: true,
          exclusive: true,
        }),
      });
      setVOpen(false);
      setMsg(tr("Voucher created"));
      await vouchers.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Action failed"));
    }
  };

  const createBundle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shopId) return;
    setMsg("");
    try {
      await apiFetch("/promotions/bundles", {
        method: "POST",
        body: JSON.stringify({
          shop_id: shopId, code: bCode, title_en: bTitleEn, items_summary: bItems,
          bundle_price: bPrice, regular_price: bReg, start_hour: Number(bStart), end_hour: Number(bEnd),
        }),
      });
      setBOpen(false);
      setMsg(tr("Bundle deal created"));
      await bundles.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Action failed"));
    }
  };

  const toggleBundle = async (id: string) => {
    try {
      await apiFetch(`/promotions/bundles/${id}/toggle`, { method: "PATCH" });
      await bundles.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Action failed"));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={tr("Loyalty & Offers")}
        subtitle={tr("Merchant-scoped buyer point wallets, guest receipt claims, and promotional vouchers")}
        action={
          can("loyalty", "create") && (
            <div className="flex items-center gap-2">
              <Button variant="secondary" className="h-9" onClick={() => setBOpen(true)}>
                <Sparkles className="size-4" /> {tr("New Bundle Deal")}
              </Button>
              <Button className="h-9" onClick={() => setVOpen(true)}>
                <Plus className="size-4" /> {tr("New Voucher")}
              </Button>
            </div>
          )
        }
      />
      <ErrorNote>{wallets.error || vouchers.error || bundles.error}</ErrorNote>
      {msg && <Card className="p-3 text-sm">{msg}</Card>}

      <Section title={tr("Promotional Vouchers")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">{tr("Code")}</th>
                <th className="px-4 py-2.5">{tr("Title")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Discount")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Min Spend")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Remaining")}</th>
                <th className="px-4 py-2.5">{tr("Rules")}</th>
                <th className="px-4 py-2.5">{tr("Status")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(vouchers.data ?? []).map((v) => (
                <tr key={v.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold flex items-center gap-1.5"><Ticket className="size-3.5 text-primary" /> {v.code}</td>
                  <td className="px-4 py-2.5 khmer-safe">{v.title_en} {v.title_km && <span className="text-muted-foreground">· {v.title_km}</span>}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{v.discount_value} {v.discount_type === "PERCENT" ? "%" : v.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{v.min_order_amount} {v.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{v.remaining_uses} / {v.max_uses}</td>
                  <td className="px-4 py-2.5 text-xs text-muted-foreground">
                    {v.exclude_delivery ? tr("Excl. delivery") : tr("Incl. delivery")} · {v.exclusive ? tr("Exclusive") : tr("Stackable")}
                  </td>
                  <td className="px-4 py-2.5"><Badge tone={v.active ? "success" : "warning"}>{v.active ? "ACTIVE" : "PAUSED"}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
          {(vouchers.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>

      <Section title={tr("Scheduled Bundles & Happy Hour")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">{tr("Code")}</th>
                <th className="px-4 py-2.5">{tr("Title")}</th>
                <th className="px-4 py-2.5">{tr("Window")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Bundle Price")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Savings")}</th>
                <th className="px-4 py-2.5">{tr("Status")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Actions")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(bundles.data ?? []).map((b) => (
                <tr key={b.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold">{b.code}</td>
                  <td className="px-4 py-2.5 khmer-safe">
                    <span className="font-medium">{b.title_en}</span>
                    {b.items_summary && <span className="block text-xs text-muted-foreground">{b.items_summary}</span>}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs whitespace-nowrap">
                    <Clock className="mr-1 inline size-3.5 text-muted-foreground" />
                    {String(b.start_hour).padStart(2, "0")}:00–{String(b.end_hour).padStart(2, "0")}:00
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums font-semibold">{b.bundle_price} {b.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-success">-{b.savings}</td>
                  <td className="px-4 py-2.5"><Badge tone={b.active ? "success" : "warning"}>{b.active ? "ACTIVE" : "PAUSED"}</Badge></td>
                  <td className="px-4 py-2.5 text-right">
                    {can("loyalty", "update") && (
                      <Button variant="secondary" className="h-7 text-xs" onClick={() => toggleBundle(b.id)}>
                        {b.active ? tr("Pause") : tr("Activate")}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {(bundles.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>

      <Section title={tr("Buyer Point Wallets")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">{tr("Buyer Ref")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Available Points")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Held Points")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Debt")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(wallets.data ?? []).map((w) => (
                <tr key={w.id}>
                  <td className="px-4 py-2.5 font-mono text-xs flex items-center gap-1.5"><Gift className="size-3.5 text-primary" /> {w.buyer_ref}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums font-semibold text-success">{w.available}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{w.held}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-danger">{w.debt}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {(wallets.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>

      <Modal open={vOpen} onClose={() => setVOpen(false)} title={tr("New Voucher")}>
        <form onSubmit={createVoucher} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Code")}
              <Input required value={code} onChange={(e) => setCode(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Discount Type")}
              <Select value={dtype} onChange={(e) => setDtype(e.target.value)}>
                <option value="FIXED">{tr("Fixed Amount")}</option>
                <option value="PERCENT">{tr("Percentage")}</option>
              </Select>
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Title (EN)")}
              <Input required value={titleEn} onChange={(e) => setTitleEn(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Title (KM)")}
              <Input value={titleKm} onChange={(e) => setTitleKm(e.target.value)} />
            </label>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Discount Value")}
              <Input type="number" required value={dval} onChange={(e) => setDval(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Min Spend")}
              <Input type="number" required value={minSpend} onChange={(e) => setMinSpend(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Max Uses")}
              <Input type="number" required value={maxUses} onChange={(e) => setMaxUses(e.target.value)} />
            </label>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setVOpen(false)}>{tr("Cancel")}</Button>
            <Button type="submit">{tr("Save")}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={bOpen} onClose={() => setBOpen(false)} title={tr("New Bundle Deal")}>
        <form onSubmit={createBundle} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Code")}
              <Input required value={bCode} onChange={(e) => setBCode(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Title (EN)")}
              <Input required value={bTitleEn} onChange={(e) => setBTitleEn(e.target.value)} />
            </label>
          </div>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Included Items")}
            <Input value={bItems} onChange={(e) => setBItems(e.target.value)} />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Bundle Price")}
              <Input type="number" required value={bPrice} onChange={(e) => setBPrice(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Regular Price")}
              <Input type="number" required value={bReg} onChange={(e) => setBReg(e.target.value)} />
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Start Hour (0-23)")}
              <Input type="number" min={0} max={23} required value={bStart} onChange={(e) => setBStart(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("End Hour (1-24)")}
              <Input type="number" min={1} max={24} required value={bEnd} onChange={(e) => setBEnd(e.target.value)} />
            </label>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setBOpen(false)}>{tr("Cancel")}</Button>
            <Button type="submit">{tr("Save")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
