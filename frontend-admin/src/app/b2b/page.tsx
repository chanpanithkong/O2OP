"use client";

import React, { useState } from "react";
import { Building2, Check, FileText, Plus, Wallet } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, Button, Card, Input, Modal, PageHeader, Section, Select } from "@/components/ui";
import { apiFetch } from "@/lib/api";

interface Account {
  id: string;
  shop_id: string;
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
  revision_hash: string;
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

interface Statement {
  company_name: string;
  currency: string;
  opening_balance: string;
  billed_total: string;
  paid_total: string;
  closing_balance: string;
  lines: { date: string; type: string; ref: string; debit: string; credit: string }[];
}

export default function B2BPage() {
  const { tr, can, branches } = useAuth();
  const accounts = useData<Account[]>("/business/accounts", 30000);
  const pos = useData<PO[]>("/business/purchase-orders", 15000);
  const recs = useData<Receivable[]>("/receivables", 15000);

  const [msg, setMsg] = useState("");
  const [accOpen, setAccOpen] = useState(false);
  const [companyName, setCompanyName] = useState("");
  const [regNo, setRegNo] = useState("");
  const [creditLimit, setCreditLimit] = useState("500");
  const [termsDays, setTermsDays] = useState("30");
  const [currency, setCurrency] = useState("USD");

  const [allocRec, setAllocRec] = useState<Receivable | null>(null);
  const [receiptRef, setReceiptRef] = useState("BANK-TRF-001");
  const [allocAmt, setAllocAmt] = useState("");
  const [stmt, setStmt] = useState<Statement | null>(null);

  const shopId = branches[0]?.shop_id || accounts.data?.[0]?.shop_id || "";

  const createAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shopId) return;
    setMsg("");
    try {
      await apiFetch("/business/accounts", {
        method: "POST",
        body: JSON.stringify({
          shop_id: shopId,
          company_name: companyName,
          registration_no: regNo,
          credit_limit: creditLimit,
          currency,
          terms_days: Number(termsDays),
        }),
      });
      setAccOpen(false);
      setCompanyName("");
      setRegNo("");
      setMsg(tr("Business account created"));
      await accounts.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Action failed"));
    }
  };

  const approvePo = async (po: PO) => {
    setMsg("");
    try {
      await apiFetch(`/business/purchase-orders/${po.id}/approve`, {
        method: "POST",
        body: JSON.stringify({ revision_hash: po.revision_hash }),
      });
      setMsg(tr("Purchase order approved"));
      await Promise.all([pos.reload(), accounts.reload()]);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Approval failed"));
    }
  };

  const fulfillPo = async (po: PO) => {
    setMsg("");
    try {
      await apiFetch(`/business/purchase-orders/${po.id}/fulfill`, { method: "POST" });
      setMsg(tr("Receivable invoice generated"));
      await Promise.all([pos.reload(), recs.reload()]);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Fulfill failed"));
    }
  };

  const submitAlloc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!allocRec) return;
    setMsg("");
    try {
      await apiFetch(`/receivables/${allocRec.id}/allocations`, {
        method: "POST",
        body: JSON.stringify({ receipt_ref: receiptRef, amount: allocAmt }),
      });
      setAllocRec(null);
      setMsg(tr("Receipt allocated to invoice"));
      await Promise.all([recs.reload(), accounts.reload()]);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Allocation failed"));
    }
  };

  const openStatement = async (a: Account) => {
    try {
      const res = await apiFetch<Statement>(`/business/accounts/${a.id}/statement`);
      setStmt(res);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Could not load statement"));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={tr("Company Purchasing")}
        subtitle={tr("Verified B2B accounts, contract pricing, PO approvals, trade credit, and receivables")}
        action={
          can("b2b", "create") && (
            <Button className="h-9" onClick={() => setAccOpen(true)}>
              <Plus className="size-4" /> {tr("New Company Account")}
            </Button>
          )
        }
      />
      <ErrorNote>{accounts.error || pos.error || recs.error}</ErrorNote>
      {msg && <Card className="p-3 text-sm">{msg}</Card>}

      <Section title={tr("Verified Business Accounts")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-muted/40 text-muted-foreground">
              <tr>
                <th className="px-3 py-2.5">{tr("Company")}</th>
                <th className="px-3 py-2.5">{tr("Tier")}</th>
                <th className="px-3 py-2.5 text-right">{tr("Credit Limit")}</th>
                <th className="px-3 py-2.5 text-right">{tr("Used")}</th>
                <th className="px-3 py-2.5 text-right">{tr("Available")}</th>
                <th className="px-3 py-2.5">{tr("Terms")}</th>
                <th className="px-3 py-2.5">{tr("Status")}</th>
                <th className="px-3 py-2.5 text-right">{tr("Actions")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(accounts.data ?? []).map((a) => (
                <tr key={a.id} className="hover:bg-muted/30">
                  <td className="px-3 py-2.5 font-medium whitespace-nowrap flex items-center gap-1.5"><Building2 className="size-3.5 text-primary shrink-0" /> {a.company_name}</td>
                  <td className="px-3 py-2.5"><Badge tone="info">{a.tier}</Badge></td>
                  <td className="px-3 py-2.5 text-right font-mono tabular-nums whitespace-nowrap">{a.credit_limit} {a.currency}</td>
                  <td className="px-3 py-2.5 text-right font-mono tabular-nums whitespace-nowrap">{a.credit_used} {a.currency}</td>
                  <td className="px-3 py-2.5 text-right font-mono tabular-nums whitespace-nowrap text-success">{a.credit_available} {a.currency}</td>
                  <td className="px-3 py-2.5 font-mono whitespace-nowrap">Net {a.terms_days}d</td>
                  <td className="px-3 py-2.5"><Badge tone={a.state === "ACTIVE" ? "success" : "warning"}>{a.state}</Badge></td>
                  <td className="px-3 py-2.5 text-right whitespace-nowrap">
                    <Button variant="secondary" className="h-7 text-xs" onClick={() => openStatement(a)}>
                      <FileText className="size-3.5" /> {tr("Statement")}
                    </Button>
                  </td>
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
                  <th className="px-4 py-2.5">{tr("PO #")}</th>
                  <th className="px-4 py-2.5 text-right">{tr("Amount")}</th>
                  <th className="px-4 py-2.5">{tr("Status")}</th>
                  <th className="px-4 py-2.5 text-right">{tr("Actions")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(pos.data ?? []).map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold">{p.po_number}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{p.total_amount} {p.currency}</td>
                    <td className="px-4 py-2.5"><Badge tone={p.state === "APPROVED" || p.state === "COMMITTED" ? "success" : "warning"}>{p.state}</Badge></td>
                    <td className="px-4 py-2.5 text-right">
                      {p.state === "PENDING_APPROVAL" && can("b2b", "approve") && (
                        <Button variant="secondary" className="h-7 text-xs" onClick={() => approvePo(p)}>
                          <Check className="size-3.5" /> {tr("Approve")}
                        </Button>
                      )}
                      {p.state === "APPROVED" && can("b2b", "update") && (
                        <Button variant="secondary" className="h-7 text-xs" onClick={() => fulfillPo(p)}>
                          {tr("Fulfill")}
                        </Button>
                      )}
                    </td>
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
                  <th className="px-4 py-2.5">{tr("Invoice")}</th>
                  <th className="px-4 py-2.5 text-right">{tr("Original")}</th>
                  <th className="px-4 py-2.5 text-right">{tr("Remaining")}</th>
                  <th className="px-4 py-2.5">{tr("Status")}</th>
                  <th className="px-4 py-2.5 text-right">{tr("Actions")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(recs.data ?? []).map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold">{r.invoice_no}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{r.original_amount} {r.currency}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{r.remaining} {r.currency}</td>
                    <td className="px-4 py-2.5"><Badge tone={r.state === "PAID" ? "success" : "warning"}>{r.state}</Badge></td>
                    <td className="px-4 py-2.5 text-right">
                      {r.state !== "PAID" && can("b2b", "approve") && (
                        <Button variant="secondary" className="h-7 text-xs" onClick={() => { setAllocRec(r); setAllocAmt(r.remaining); }}>
                          <Wallet className="size-3.5" /> {tr("Allocate")}
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {(recs.data ?? []).length === 0 && <Empty />}
          </div>
        </Section>
      </div>

      <Modal open={accOpen} onClose={() => setAccOpen(false)} title={tr("New Company Account")}>
        <form onSubmit={createAccount} className="space-y-3">
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Company Name")}
            <Input required value={companyName} onChange={(e) => setCompanyName(e.target.value)} placeholder={tr("Company Name")} />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Registration No")}
              <Input value={regNo} onChange={(e) => setRegNo(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Currency")}
              <Select value={currency} onChange={(e) => setCurrency(e.target.value)}>
                <option value="USD">{tr("USD")}</option>
                <option value="KHR">{tr("KHR")}</option>
              </Select>
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Credit Limit")}
              <Input type="number" required value={creditLimit} onChange={(e) => setCreditLimit(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Terms (Days)")}
              <Input type="number" required value={termsDays} onChange={(e) => setTermsDays(e.target.value)} />
            </label>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setAccOpen(false)}>{tr("Cancel")}</Button>
            <Button type="submit">{tr("Save")}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!allocRec} onClose={() => setAllocRec(null)} title={tr("Allocate Company Receipt")}>
        <form onSubmit={submitAlloc} className="space-y-3">
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Bank Receipt Reference")}
            <Input required value={receiptRef} onChange={(e) => setReceiptRef(e.target.value)} />
          </label>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Amount")}
            <Input type="number" step="0.01" required value={allocAmt} onChange={(e) => setAllocAmt(e.target.value)} />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setAllocRec(null)}>{tr("Cancel")}</Button>
            <Button type="submit">{tr("Allocate")}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!stmt} onClose={() => setStmt(null)} title={stmt ? `${tr("Statement")}: ${stmt.company_name}` : tr("Statement")}>
        {stmt && (
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2 rounded-xl border border-border bg-muted/30 p-3 font-mono tabular-nums">
              <div>{tr("Opening")}: <b>{stmt.opening_balance} {stmt.currency}</b></div>
              <div>{tr("Billed")}: <b>{stmt.billed_total} {stmt.currency}</b></div>
              <div>{tr("Paid")}: <b className="text-success">{stmt.paid_total} {stmt.currency}</b></div>
              <div>{tr("Closing")}: <b className="text-primary">{stmt.closing_balance} {stmt.currency}</b></div>
            </div>
            <div className="max-h-60 overflow-y-auto divide-y divide-border rounded-xl border border-border">
              {stmt.lines.map((l, i) => (
                <div key={i} className="flex items-center justify-between px-3 py-2 font-mono">
                  <span>{l.type} · {l.ref}</span>
                  <span>{l.debit !== "0.00" && l.debit !== "0" ? `+${l.debit}` : `-${l.credit}`}</span>
                </div>
              ))}
              {stmt.lines.length === 0 && <div className="p-4 text-center text-muted-foreground">{tr("No records found")}</div>}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
