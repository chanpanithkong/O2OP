"use client";

import { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, type FieldDef, FormModal, NoBranch, OfflineNote, Status, TD, Table, Tabs, useBranch, useData, useRun } from "@/components/kso";
import { Button, Card, PageHeader } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { json, money, when } from "@/lib/kso";

interface Payment { id: string; order_no: string; method: string; amount: string; currency: string; status: string; ref: string; at: string; refundable: string }
interface Refund { id: string; order_no: string; method: string; amount: string; currency: string; reason: string; state: string; requester_id: string | null; version: number; created_at: string }
interface Case { id: string; type: string; order_no: string | null; payment_id: string | null; amount: string; currency: string; details: Record<string, unknown> | null; version: number; created_at: string }
interface Shift { id: string; number: string; cashier: string; state: string; currency: string }
type Dialog = { title: string; intro: string; submit: string; danger?: boolean; fields: FieldDef[]; go: (v: Record<string, string>) => Promise<unknown> };

export default function PaymentsPage() {
  const { can, tr, ts, user } = useAuth();
  const b = useBranch();
  const reviewer = can("payments", "approve");
  const scope = b ? `?outlet_id=${b.id}` : "";
  const pays = useData<Payment[]>(b ? `/payments${scope}` : null, 15000);
  const refunds = useData<Refund[]>(b ? `/refunds${scope}` : null, 15000);
  const cases = useData<Case[]>(b && reviewer ? `/payment-cases${scope}` : null, 15000);
  const [tab, setTab] = useState("payments");
  const [d, setD] = useState<Dialog | null>(null);
  const act = useRun();
  if (!b) return <NoBranch />;
  const reload = async () => { await Promise.all([pays.reload(), refunds.reload(), cases.reload()]); };
  const post = async (path: string, body?: unknown) => { await apiFetch(path, json("POST", body)); await reload(); };
  const reason: FieldDef = { name: "reason", label: "Reason", type: "textarea" };
  const approve = (r: Refund) => act.run(async () => {
    let fields = [reason];
    if (r.method === "CASH") {
      const open = (await apiFetch<Shift[]>(`/shifts${scope}`)).filter((s) => s.state === "OPEN" && s.currency === r.currency);
      if (open.length === 0) throw new Error(tr("A cash refund needs an open drawer at this branch."));
      fields = [{ name: "shift_id", label: "Drawer that pays", type: "select", options: open.map((s) => ({ value: s.id, label: `${s.number} · ${s.cashier}` })) }, reason];
    }
    setD({ title: "Approve refund", intro: `${r.order_no} · ${money(r.amount, r.currency)} · ${r.reason}`, submit: "Approve", fields, go: (v) => post(`/refunds/${r.id}/approve`, { version: r.version, approve: true, reason: v.reason, shift_id: v.shift_id || null }) });
  });
  return (
    <div className="space-y-5">
      <PageHeader title="Payments & Refunds" subtitle="Only money the bank or the drawer confirmed appears here" />
      <OfflineNote />
      <ErrorNote>{pays.error || refunds.error || cases.error || act.error}</ErrorNote>
      <Tabs value={tab} onChange={setTab} items={[{ id: "payments", label: "Payments" }, { id: "refunds", label: "Refunds", count: refunds.data?.filter((r) => ["REQUESTED", "SUBMITTED"].includes(r.state)).length }, ...(reviewer ? [{ id: "cases", label: "Cases to check", count: cases.data?.length }] : [])]} />
      <Card>
        {tab === "payments" && (
          <Table head={["Time", "Order", "Method", "Reference", "Amount", "Status", ""]} empty={pays.data?.length === 0}>
            {pays.data?.map((p) => (
              <tr key={p.id}><td className={TD}>{when(p.at)}</td><td className={`${TD} font-medium`}>{p.order_no}</td><td className={TD}>{ts(p.method)}</td><td className={`${TD} font-mono text-xs`}>{p.ref}</td><td className={`${TD} tabular-nums`}>{money(p.amount, p.currency)}</td><td className={TD}><Status value={p.status} /></td>
                <td className={`${TD} text-right`}>{can("payments", "create") && Number(p.refundable) > 0 && <Button size="sm" variant="outline" onClick={() => setD({ title: "Request refund", intro: `${p.order_no} · ${tr("up to")} ${money(p.refundable, p.currency)}`, submit: "Send for approval", fields: [{ name: "amount", label: "Amount", type: "number", value: p.refundable }, reason], go: (v) => post(`/payments/${p.id}/refunds`, v) })}>{tr("Refund")}</Button>}</td></tr>
            ))}
          </Table>
        )}
        {tab === "refunds" && (
          <Table head={["Time", "Order", "Method", "Amount", "Reason", "Status", ""]} empty={refunds.data?.length === 0}>
            {refunds.data?.map((r) => (
              <tr key={r.id}><td className={TD}>{when(r.created_at)}</td><td className={`${TD} font-medium`}>{r.order_no}</td><td className={TD}>{ts(r.method)}</td><td className={`${TD} tabular-nums`}>{money(r.amount, r.currency)}</td><td className={`${TD} khmer-safe`}>{r.reason}</td><td className={TD}><Status value={r.state} /></td>
                <td className={`${TD} space-x-2 text-right whitespace-nowrap`}>
                  {r.state === "REQUESTED" && reviewer && r.requester_id !== user?.id && <><Button size="sm" disabled={act.busy} onClick={() => approve(r)}>{tr("Approve")}</Button><Button size="sm" variant="danger" onClick={() => setD({ title: "Reject refund", intro: `${r.order_no} · ${money(r.amount, r.currency)}`, submit: "Reject", danger: true, fields: [reason], go: (v) => post(`/refunds/${r.id}/approve`, { version: r.version, approve: false, reason: v.reason }) })}>{tr("Reject")}</Button></>}
                  {r.state === "SUBMITTED" && can("payments", "process") && <Button size="sm" variant="outline" disabled={act.busy} onClick={() => act.run(() => post(`/refunds/${r.id}/check`))}>{tr("Check with the bank")}</Button>}
                </td></tr>
            ))}
          </Table>
        )}
        {tab === "cases" && (
          <Table head={["Time", "Type", "Order", "Amount", "Details", ""]} empty={cases.data?.length === 0}>
            {cases.data?.map((c) => (
              <tr key={c.id}><td className={TD}>{when(c.created_at)}</td><td className={TD}>{ts(c.type)}</td><td className={`${TD} font-medium`}>{c.order_no ?? "—"}</td><td className={`${TD} tabular-nums`}>{money(c.amount, c.currency)}</td><td className={`${TD} max-w-xs truncate text-xs text-muted-foreground`}>{c.details && Object.entries(c.details).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join(" · ")}</td>
                <td className={`${TD} space-x-2 text-right whitespace-nowrap`}>{(c.payment_id ? (["REFUND", "CLOSE"] as const) : (["CLOSE"] as const)).map((action) => <Button key={action} size="sm" variant={action === "REFUND" ? "primary" : "outline"} onClick={() => setD({ title: action === "REFUND" ? "Send the money back" : "Close case", intro: `${c.order_no ?? ""} · ${money(c.amount, c.currency)}`, submit: "Confirm", fields: [reason], go: (v) => post(`/payment-cases/${c.id}/resolve`, { version: c.version, action, reason: v.reason }) })}>{tr(action === "REFUND" ? "Send the money back" : "Close case")}</Button>)}</td></tr>
            ))}
          </Table>
        )}
      </Card>
      {d && <FormModal title={d.title} intro={d.intro} submit={d.submit} danger={d.danger} fields={d.fields} onSubmit={d.go} onClose={() => setD(null)} />}
    </div>
  );
}
