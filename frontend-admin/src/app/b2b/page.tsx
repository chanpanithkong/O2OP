"use client";

import React from "react";
import { Building2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, PageHeader, Section } from "@/components/ui";

interface Account {
  id: string;
  company_name: string;
  registration_no: string;
  tier: string;
  credit_limit: string;
  credit_used: string;
  credit_available: string;
  currency: string;
  terms_days: number;
  state: string;
}

interface PO {
  id: string;
  po_number: string;
  requester_ref: string;
  approver_ref: string | null;
  total_amount: string;
  currency: string;
  state: string;
}

interface Receivable {
  id: string;
  invoice_no: string;
  original_amount: string;
  paid_amount: string;
  remaining: string;
  currency: string;
  due_date: string;
  state: string;
}

export default function B2BPage() {
  const { tr } = useAuth();
  const accounts = useData<Account[]>("/business/accounts", 30000);
  const pos = useData<PO[]>("/business/purchase-orders", 15000);
  const recs = useData<Receivable[]>("/receivables", 15000);

  return (
    <div className="space-y-5">
      <PageHeader title={tr("Company Purchasing")} subtitle={tr("Verified B2B accounts, contract pricing, PO approvals, trade credit, and receivables")} />
      <ErrorNote>{accounts.error || pos.error || recs.error}</ErrorNote>

      <Section title={tr("Verified Business Accounts")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">Company</th>
                <th className="px-4 py-2.5">Tier</th>
                <th className="px-4 py-2.5 text-right">Credit Limit</th>
                <th className="px-4 py-2.5 text-right">Used</th>
                <th className="px-4 py-2.5 text-right">Available</th>
                <th className="px-4 py-2.5">Terms</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(accounts.data ?? []).map((a) => (
                <tr key={a.id} className="hover:bg-muted/30">
                  <td className="px-4 py-2.5 font-medium flex items-center gap-2"><Building2 className="size-4 text-primary" /> {a.company_name}</td>
                  <td className="px-4 py-2.5"><Badge tone="info">{a.tier}</Badge></td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{a.credit_limit} {a.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{a.credit_used} {a.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-success">{a.credit_available} {a.currency}</td>
                  <td className="px-4 py-2.5 font-mono">Net {a.terms_days}d</td>
                  <td className="px-4 py-2.5"><Badge tone={a.state === "ACTIVE" ? "success" : "warning"}>{a.state}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
          {(accounts.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Section title={tr("Purchase Orders")} flush>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
                <tr>
                  <th className="px-4 py-2.5">PO #</th>
                  <th className="px-4 py-2.5 text-right">Amount</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(pos.data ?? []).map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold">{p.po_number}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{p.total_amount} {p.currency}</td>
                    <td className="px-4 py-2.5"><Badge tone={p.state === "APPROVED" || p.state === "COMMITTED" ? "success" : "warning"}>{p.state}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {(pos.data ?? []).length === 0 && <Empty />}
          </div>
        </Section>

        <Section title={tr("Receivables & Invoices")} flush>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
                <tr>
                  <th className="px-4 py-2.5">Invoice</th>
                  <th className="px-4 py-2.5 text-right">Original</th>
                  <th className="px-4 py-2.5 text-right">Remaining</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(recs.data ?? []).map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold">{r.invoice_no}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{r.original_amount} {r.currency}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{r.remaining} {r.currency}</td>
                    <td className="px-4 py-2.5"><Badge tone={r.state === "PAID" ? "success" : "warning"}>{r.state}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {(recs.data ?? []).length === 0 && <Empty />}
          </div>
        </Section>
      </div>
    </div>
  );
}
