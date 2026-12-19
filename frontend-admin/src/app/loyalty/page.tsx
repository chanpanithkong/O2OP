"use client";

import React from "react";
import { Gift, Ticket } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, PageHeader, Section } from "@/components/ui";

interface WalletRow {
  id: string;
  buyer_ref: string;
  available: number;
  held: number;
  debt: number;
}

interface VoucherRow {
  id: string;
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

export default function LoyaltyPage() {
  const { tr } = useAuth();
  const wallets = useData<WalletRow[]>("/wallets", 30000);
  const vouchers = useData<VoucherRow[]>("/vouchers", 30000);

  return (
    <div className="space-y-5">
      <PageHeader title={tr("Loyalty & Offers")} subtitle={tr("Merchant-scoped buyer point wallets, guest receipt claims, and promotional vouchers")} />
      <ErrorNote>{wallets.error || vouchers.error}</ErrorNote>

      <Section title={tr("Promotional Vouchers")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">Code</th>
                <th className="px-4 py-2.5">Title</th>
                <th className="px-4 py-2.5 text-right">Discount</th>
                <th className="px-4 py-2.5 text-right">Min Spend</th>
                <th className="px-4 py-2.5 text-right">Remaining</th>
                <th className="px-4 py-2.5">Rules</th>
                <th className="px-4 py-2.5">Status</th>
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
                    {v.exclude_delivery ? "Excl. delivery" : "Incl. delivery"} · {v.exclusive ? "Exclusive" : "Stackable"}
                  </td>
                  <td className="px-4 py-2.5"><Badge tone={v.active ? "success" : "warning"}>{v.active ? "ACTIVE" : "PAUSED"}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
          {(vouchers.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>

      <Section title={tr("Buyer Point Wallets")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">Buyer Ref</th>
                <th className="px-4 py-2.5 text-right">Available Points</th>
                <th className="px-4 py-2.5 text-right">Held Points</th>
                <th className="px-4 py-2.5 text-right">Debt</th>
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
    </div>
  );
}
