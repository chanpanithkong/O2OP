"use client";

import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, FormModal, NoBranch, OfflineNote, Status, TD, Table, Tabs, useBranch, useData, useOperationKey } from "@/components/kso";
import { Button, Card, Input, Modal, PageHeader } from "@/components/ui";
import { ApiError, apiFetch } from "@/lib/api";
import { detail, json, pick, when } from "@/lib/kso";

interface Balance { id: string; sku_id: string; sku: string; unit: string; attributes: Record<string, string>; title_km: string; title_en: string; on_hand: string; held: string; blocked: string; buffer: string; available: string; low_at: string; level: string; suspended: boolean }
interface Request { id: string; sku: string; kind: string; quantity: string; on_hand: string; evidence: string; state: string; requested_by: string; mine: boolean; version: number; created_at: string }
interface Move { id: string; delta: string; on_hand_after: string; reason: string; evidence: string | null; at: string }
type Dialog = { kind: "RECEIPT" | "COUNT" | "SHRINKAGE" | "policy" | "history"; b: Balance } | { kind: "decide"; r: Request; approve: boolean };
const TITLES = { RECEIPT: "Goods received", COUNT: "Stock count", SHRINKAGE: "Lost or damaged" };
const LABELS = { RECEIPT: "Quantity received", COUNT: "Quantity on the shelf", SHRINKAGE: "Quantity lost" };

function History({ b, onClose }: { b: Balance; onClose: () => void }) {
  const { ts } = useAuth();
  const { data, error } = useData<Move[]>(`/inventory/${b.id}/movements`);
  return <Modal open onClose={onClose} title={b.sku}><ErrorNote>{error}</ErrorNote><Table head={["Time", "Reason", "Change", "On hand", "Note"]} empty={data?.length === 0}>{data?.map((m) => <tr key={m.id}><td className={TD}>{when(m.at)}</td><td className={TD}>{ts(m.reason)}</td><td className={`${TD} font-semibold tabular-nums`}>{Number(m.delta) > 0 && "+"}{m.delta}</td><td className={`${TD} tabular-nums`}>{m.on_hand_after}</td><td className={`${TD} text-xs khmer-safe`}>{m.evidence}</td></tr>)}</Table></Modal>;
}

export default function InventoryPage() {
  const { can, tr, ts } = useAuth();
  const b = useBranch();
  const [tab, setTab] = useState("stock");
  const [level, setLevel] = useState("");
  const [typed, setTyped] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => { const t = setTimeout(() => setQ(typed.trim()), 300); return () => clearTimeout(t); }, [typed]);
  const stock = useData<Balance[]>(b ? `/inventory?outlet_id=${b.id}${level ? `&level=${level}` : ""}${q ? `&q=${encodeURIComponent(q)}` : ""}` : null, 10000);
  const requests = useData<Request[]>(b ? `/inventory/requests?outlet_id=${b.id}` : null, 15000);
  const [d, setD] = useState<Dialog | null>(null);
  const key = useOperationKey();
  if (!b) return <NoBranch />;
  const reload = async () => { await Promise.all([stock.reload(), requests.reload()]); };
  const pending = requests.data?.filter((r) => r.state === "PENDING").length;
  return (
    <div className="space-y-5">
      <PageHeader title="Inventory" subtitle="Online orders, tables and the counter share these quantities" />
      <OfflineNote />
      <ErrorNote>{stock.error || requests.error}</ErrorNote>
      <Tabs value={tab} onChange={setTab} items={[{ id: "stock", label: "Stock" }, { id: "requests", label: "Counts and losses", count: pending }]} />
      {tab === "stock" ? (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3 p-4">
            <div className="relative w-full max-w-xs"><Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" /><Input className="pl-9" placeholder={tr("Code, barcode or name")} value={typed} onChange={(e) => setTyped(e.target.value)} /></div>
            <Tabs value={level} onChange={setLevel} items={[{ id: "", label: "All" }, { id: "LOW", label: "Low" }, { id: "OUT", label: "Out of stock" }]} />
          </div>
          <Table head={["Item", "Available", "On hand", "Reserved", "Blocked", "Safety buffer", "Level", ""]} empty={stock.data?.length === 0}>
            {stock.data?.map((x) => (
              <tr key={x.id}>
                <td className={TD}><b className="font-medium khmer-safe">{pick(x, "title")}</b><span className="block text-xs text-muted-foreground">{x.sku}{detail(x) && ` · ${detail(x)}`}</span></td>
                <td className={`${TD} text-base font-semibold tabular-nums`}>{x.available} <span className="text-xs font-normal text-muted-foreground">{ts(x.unit)}</span></td>
                {[x.on_hand, x.held, x.blocked, x.buffer].map((n, i) => <td key={i} className={`${TD} tabular-nums`}>{n}</td>)}
                <td className={TD}><Status value={x.suspended ? "SUSPENDED" : x.level} /></td>
                <td className={`${TD} space-x-1.5 text-right whitespace-nowrap`}>
                  {can("inventory", "create") && <><Button size="sm" onClick={() => setD({ kind: "RECEIPT", b: x })}>{tr("Receive")}</Button><Button size="sm" variant="outline" onClick={() => setD({ kind: "COUNT", b: x })}>{tr("Count")}</Button><Button size="sm" variant="outline" onClick={() => setD({ kind: "SHRINKAGE", b: x })}>{tr("Loss")}</Button></>}
                  {can("inventory", "update") && <Button size="sm" variant="ghost" onClick={() => setD({ kind: "policy", b: x })}>{tr("Limits")}</Button>}
                  <Button size="sm" variant="ghost" onClick={() => setD({ kind: "history", b: x })}>{tr("History")}</Button>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      ) : (
        <Card>
          {requests.data?.length === 0 && <Empty />}
          <ul className="divide-y divide-border">
            {requests.data?.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 text-sm khmer-safe">
                <span><b>{r.sku}</b> · {ts(r.kind)} <b className="tabular-nums">{r.quantity}</b> · {tr("On hand")} {r.on_hand}<span className="block text-xs text-muted-foreground">{r.requested_by} · {when(r.created_at)} · {r.evidence}</span></span>
                <span className="flex items-center gap-2"><Status value={r.state} />{r.state === "PENDING" && !r.mine && can("inventory", "approve") && <><Button size="sm" onClick={() => setD({ kind: "decide", r, approve: true })}>{tr("Approve")}</Button><Button size="sm" variant="danger" onClick={() => setD({ kind: "decide", r, approve: false })}>{tr("Reject")}</Button></>}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {d && (d.kind === "RECEIPT" || d.kind === "COUNT" || d.kind === "SHRINKAGE") && <FormModal title={TITLES[d.kind]} intro={`${d.b.sku} · ${pick(d.b, "title")}`} submit={d.kind === "RECEIPT" ? "Add to stock" : "Send for approval"} fields={[{ name: "quantity", label: LABELS[d.kind], type: "number" }, { name: "evidence", label: d.kind === "RECEIPT" ? "Delivery note number" : "What happened?", hint: d.kind === "RECEIPT" ? undefined : "A second person must approve before the stock changes." }]} onClose={() => { key.next(); setD(null); }} onSubmit={async (v) => {
        try {
          await apiFetch("/inventory/movements", json("POST", { outlet_id: b.id, sku_id: d.b.sku_id, reason: d.kind, ...v }, key.get()));
        } catch (e) {
          if (e instanceof ApiError && e.status > 0 && e.status < 500) key.next();
          throw e;
        }
        key.next();
        await reload();
      }} />}
      {d?.kind === "policy" && <FormModal title="Limits" intro={`${d.b.sku} · ${pick(d.b, "title")}`} fields={[{ name: "low_at", label: "Warn when this many are left", type: "number", value: d.b.low_at }, { name: "buffer", label: "Safety buffer kept back", type: "number", value: d.b.buffer, half: true }, { name: "blocked", label: "Blocked (damaged, on hold)", type: "number", value: d.b.blocked, half: true }]} onClose={() => setD(null)} onSubmit={async (v) => { await apiFetch(`/inventory/${d.b.id}`, json("PATCH", v)); await reload(); }} />}
      {d?.kind === "history" && <History b={d.b} onClose={() => setD(null)} />}
      {d?.kind === "decide" && <FormModal title={d.approve ? "Approve stock change" : "Reject stock change"} intro={`${d.r.sku} · ${ts(d.r.kind)} ${d.r.quantity}`} submit="Confirm" danger={!d.approve} fields={[{ name: "reason", label: "Reason" }]} onClose={() => setD(null)} onSubmit={async (v) => { await apiFetch(`/inventory/requests/${d.r.id}/decision`, json("POST", { version: d.r.version, approve: d.approve, reason: v.reason })); await reload(); }} />}
    </div>
  );
}
