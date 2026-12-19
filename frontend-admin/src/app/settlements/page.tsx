"use client";

import React from "react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, PageHeader, Section } from "@/components/ui";

interface CodRow {
  id: string;
  order_id: string;
  rider_id: string;
  due: string;
  collected: string;
  remitted: string;
  remaining: string;
  currency: string;
  state: string;
}

interface SettlementRow {
  id: string;
  provider: string;
  batch_ref: string;
  currency: string;
  gross_amount: string;
  refunds_amount: string;
  fees_amount: string;
  expected_credit: string;
  bank_credit: string;
  variance: string;
  matched_count: number;
  missing_count: number;
}

export default function SettlementsPage() {
  const { tr } = useAuth();
  const cod = useData<CodRow[]>("/cod/entries", 20000);
  const batches = useData<SettlementRow[]>("/settlements", 30000);

  return (
    <div className="space-y-5">
      <PageHeader title={tr("COD & Settlements")} subtitle={tr("Rider COD liabilities, counted shift remittances, and provider bank reconciliation")} />
      <ErrorNote>{cod.error || batches.error}</ErrorNote>

      <Section title={tr("Rider COD Ledger")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">Order</th>
                <th className="px-4 py-2.5 text-right">Collected</th>
                <th className="px-4 py-2.5 text-right">Remitted</th>
                <th className="px-4 py-2.5 text-right">Rider Liability</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(cod.data ?? []).map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-2.5 font-mono text-xs">{c.order_id.slice(0, 8)}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{c.collected} {c.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{c.remitted} {c.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-warning">{c.remaining} {c.currency}</td>
                  <td className="px-4 py-2.5"><Badge tone={c.state === "SETTLED" ? "success" : "warning"}>{c.state}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
          {(cod.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>

      <Section title={tr("Provider Settlement Batches")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">Provider</th>
                <th className="px-4 py-2.5">Batch Ref</th>
                <th className="px-4 py-2.5 text-right">Gross</th>
                <th className="px-4 py-2.5 text-right">Refunds</th>
                <th className="px-4 py-2.5 text-right">Fees</th>
                <th className="px-4 py-2.5 text-right">Expected Credit</th>
                <th className="px-4 py-2.5 text-right">Bank Credit</th>
                <th className="px-4 py-2.5 text-right">Variance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(batches.data ?? []).map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-2.5 font-medium uppercase">{s.provider}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">{s.batch_ref}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{s.gross_amount} {s.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{s.refunds_amount}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{s.fees_amount}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums font-semibold">{s.expected_credit}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{s.bank_credit}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                    <Badge tone={s.variance === "0" || s.variance === "0.00" ? "success" : "danger"}>{s.variance}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {(batches.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>
    </div>
  );
}
