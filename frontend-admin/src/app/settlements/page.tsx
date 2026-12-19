"use client";

import React, { useState } from "react";
import { Upload } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, Button, Card, Input, Modal, PageHeader, Section } from "@/components/ui";
import { apiFetch } from "@/lib/api";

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
  const { tr, can, branches } = useAuth();
  const cod = useData<CodRow[]>("/cod/entries", 20000);
  const batches = useData<SettlementRow[]>("/settlements", 30000);

  const [msg, setMsg] = useState("");
  const [impOpen, setImpOpen] = useState(false);
  const [provider, setProvider] = useState("bakong");
  const [batchRef, setBatchRef] = useState(`BATCH-${new Date().toISOString().slice(0, 10)}`);
  const [transferRef, setTransferRef] = useState("TRF-001");
  const [gross, setGross] = useState("50000");
  const [refund, setRefund] = useState("2000");
  const [fee, setFee] = useState("500");
  const [bankCredit, setBankCredit] = useState("47500");

  const shopId = branches[0]?.shop_id || "";

  const importBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shopId) return;
    setMsg("");
    try {
      await apiFetch("/settlements/import", {
        method: "POST",
        body: JSON.stringify({
          shop_id: shopId,
          provider,
          batch_ref: batchRef,
          currency: "KHR",
          bank_credit: bankCredit,
          lines: [{ transfer_ref: transferRef, gross, refund, fee }],
        }),
      });
      setImpOpen(false);
      setMsg(tr("Settlement batch imported and reconciled"));
      await batches.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Import failed"));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={tr("COD & Settlements")}
        subtitle={tr("Rider COD liabilities, counted shift remittances, and provider bank reconciliation")}
        action={
          can("settlements", "approve") && (
            <Button className="h-9" onClick={() => setImpOpen(true)}>
              <Upload className="size-4" /> {tr("Import Settlement Batch")}
            </Button>
          )
        }
      />
      <ErrorNote>{cod.error || batches.error}</ErrorNote>
      {msg && <Card className="p-3 text-sm">{msg}</Card>}

      <Section title={tr("Rider COD Ledger")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">{tr("Order")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Collected")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Remitted")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Rider Liability")}</th>
                <th className="px-4 py-2.5">{tr("Status")}</th>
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
                <th className="px-4 py-2.5">{tr("Provider")}</th>
                <th className="px-4 py-2.5">{tr("Batch Ref")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Gross")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Refunds")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Fees")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Expected Credit")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Bank Credit")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Variance")}</th>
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

      <Modal open={impOpen} onClose={() => setImpOpen(false)} title={tr("Import Settlement Batch")}>
        <form onSubmit={importBatch} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Provider")}
              <Input required value={provider} onChange={(e) => setProvider(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Batch Ref")}
              <Input required value={batchRef} onChange={(e) => setBatchRef(e.target.value)} />
            </label>
          </div>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Transfer Reference")}
            <Input required value={transferRef} onChange={(e) => setTransferRef(e.target.value)} />
          </label>
          <div className="grid grid-cols-3 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Gross")}
              <Input type="number" required value={gross} onChange={(e) => setGross(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Refunds")}
              <Input type="number" required value={refund} onChange={(e) => setRefund(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Fees")}
              <Input type="number" required value={fee} onChange={(e) => setFee(e.target.value)} />
            </label>
          </div>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Bank Credit")}
            <Input type="number" required value={bankCredit} onChange={(e) => setBankCredit(e.target.value)} />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setImpOpen(false)}>{tr("Cancel")}</Button>
            <Button type="submit">{tr("Import & Reconcile")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
