"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, FormModal, NoBranch, OfflineNote, Status, TD, Table, useBranch, useData } from "@/components/kso";
import { Button, Card, Modal, PageHeader, cn } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { json, money, when } from "@/lib/kso";

interface Statement { number: string; opening: string; cash_in: string; change_out: string; refunds_out: string; cash_sales: string; khqr_sales: string; sales: number }
interface Shift { id: string; number: string; terminal_id: string; cashier: string; mine: boolean; currency: string; opening: string; opened_at: string; closed_at: string | null; state: string; version: number; counted: string | null; expected: string | null; closing: { id: string; statement: Statement; expected: string; counted: string; variance: string; approved: boolean; explanation: string | null; version: number } | null }

export default function ShiftsPage() {
  const { can, tr } = useAuth();
  const b = useBranch();
  const { data, error, reload } = useData<Shift[]>(b ? `/shifts?outlet_id=${b.id}` : null, 15000);
  const setup = useData<{ terminals: { id: string; device_ref: string; revoked: boolean }[] }>(b ? `/outlets/${b.id}/setup` : null);
  const [d, setD] = useState<{ kind: "open" } | { kind: "close" | "approve" | "view"; s: Shift } | null>(null);
  if (!b) return <NoBranch />;
  const terminals = setup.data?.terminals.filter((t) => !t.revoked) ?? [];
  const v = d && "s" in d ? d.s : null;
  return (
    <div className="space-y-5">
      <PageHeader title="Drawer Shifts" subtitle="Count the drawer first, then the system shows the difference. Someone else approves it." action={can("shifts", "create") && terminals.length > 0 && <Button onClick={() => setD({ kind: "open" })}><Plus className="size-4" /> {tr("Open drawer")}</Button>} />
      <OfflineNote />
      <ErrorNote>{error}</ErrorNote>
      <Card>
        <Table head={["Shift", "Cashier", "Opened", "Opening float", "Expected", "Counted", "Difference", "Status", ""]} empty={data?.length === 0}>
          {data?.map((s) => (
            <tr key={s.id}>
              <td className={TD}><b className="font-medium">{s.number}</b><span className="block text-xs text-muted-foreground">{terminals.find((t) => t.id === s.terminal_id)?.device_ref}</span></td>
              <td className={TD}>{s.cashier}</td><td className={TD}>{when(s.opened_at)}</td>
              <td className={`${TD} tabular-nums`}>{money(s.opening, s.currency)}</td><td className={`${TD} tabular-nums`}>{money(s.expected, s.currency)}</td><td className={`${TD} tabular-nums`}>{money(s.counted, s.currency)}</td>
              <td className={cn(TD, "tabular-nums", s.closing && Number(s.closing.variance) !== 0 && "font-semibold text-danger")}>{money(s.closing?.variance, s.currency)}</td>
              <td className={TD}><Status value={s.state} /></td>
              <td className={`${TD} space-x-2 text-right whitespace-nowrap`}>
                {s.state === "OPEN" && s.mine && can("shifts", "process") && <Button size="sm" onClick={() => setD({ kind: "close", s })}>{tr("Count and close")}</Button>}
                {s.state === "COUNTED" && !s.mine && can("shifts", "approve") && <Button size="sm" onClick={() => setD({ kind: "approve", s })}>{tr("Approve")}</Button>}
                {s.closing && <Button size="sm" variant="outline" onClick={() => setD({ kind: "view", s })}>{tr("Statement")}</Button>}
              </td>
            </tr>
          ))}
        </Table>
      </Card>
      {d?.kind === "open" && <FormModal title="Open drawer" submit="Open" fields={[{ name: "terminal_id", label: "Terminal", type: "select", options: terminals.map((t) => ({ value: t.id, label: t.device_ref })) }, { name: "currency", label: "Currency", type: "select", value: b.currency, options: ["KHR", "USD"].map((c) => ({ value: c, label: c })), half: true }, { name: "opening", label: "Cash in the drawer now", type: "number", half: true }]} onClose={() => setD(null)} onSubmit={async (x) => { await apiFetch("/shifts", json("POST", x)); await reload(); }} />}
      {d?.kind === "close" && <FormModal title="Count and close" intro="Count all cash in the drawer, including the opening float. You cannot sell in this shift afterwards." submit="Close shift" fields={[{ name: "counted", label: "Counted cash", type: "number" }]} onClose={() => setD(null)} onSubmit={async (x) => { await apiFetch(`/shifts/${d.s.id}/close`, json("POST", { version: d.s.version, counted: x.counted })); await reload(); }} />}
      {d?.kind === "approve" && <FormModal title="Approve shift" intro={`${d.s.number} · ${tr("Difference")} ${money(d.s.closing?.variance, d.s.currency)}`} submit="Approve" fields={[{ name: "explanation", label: "Explanation of the difference", type: "textarea", optional: Number(d.s.closing?.variance) === 0 }]} onClose={() => setD(null)} onSubmit={async (x) => { await apiFetch(`/closings/${d.s.closing!.id}/approve`, json("POST", { version: d.s.closing!.version, explanation: x.explanation || null })); await reload(); }} />}
      {d?.kind === "view" && v?.closing && (
        <Modal open onClose={() => setD(null)} title={`${tr("Statement")} ${v.number}`} maxWidth="max-w-md">
          <dl className="divide-y divide-border text-sm khmer-safe">
            {([["Opening float", v.closing.statement.opening], ["Cash received", v.closing.statement.cash_in], ["Change given", v.closing.statement.change_out], ["Refunds paid", v.closing.statement.refunds_out], ["Expected", v.closing.expected], ["Counted", v.closing.counted], ["Difference", v.closing.variance], ["Cash sales", v.closing.statement.cash_sales], ["KHQR sales", v.closing.statement.khqr_sales]] as const).map(([l, x]) => <div key={l} className="flex justify-between py-2"><dt>{tr(l)}</dt><dd className="tabular-nums">{money(x, v.currency)}</dd></div>)}
            <div className="flex justify-between py-2"><dt>{tr("Number of sales")}</dt><dd>{v.closing.statement.sales}</dd></div>
            {v.closing.explanation && <div className="py-2">{v.closing.explanation}</div>}
          </dl>
        </Modal>
      )}
    </div>
  );
}
