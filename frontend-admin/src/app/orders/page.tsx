"use client";

import React, { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Printer, Search, Volume2, VolumeX } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, type FieldDef, FormModal, KhqrPanel, NoBranch, OfflineNote, ReceiptSlip, Status, Tabs, useBranch, useData, useOnline, useOperationKey, useRun } from "@/components/kso";
import { type Receipt80mmData, Receipt80mmModal } from "@/components/receipt-80mm";
import { Badge, Button, Card, Input, Modal, PageHeader, cn } from "@/components/ui";
import { ApiError, apiFetch } from "@/lib/api";
import { type IntentView, type Issue, type OrderView, type ReceiptData, clockTime, detail, json, money, pick, when } from "@/lib/kso";
import { isSoundEnabled, playOrderChime, setSoundEnabled } from "@/lib/sound";

type Dialog = { title: string; intro?: string; submit?: string; danger?: boolean; fields: FieldDef[]; go: (v: Record<string, string>) => Promise<unknown> };
interface ShiftRow { id: string; number: string; mine: boolean; state: string; currency: string }
const REMEDIES: Record<string, [string, string][]> = { DISPOSITION: [["RESTOCK", "Put back on the shelf"], ["WASTE", "Throw away"]], SHORTAGE: [["FOUND", "Item was found"]], ALLOCATION: [["DONE", "Solved"]], OTHER: [["DONE", "Solved"]] };
const EVENTS: Record<string, string> = { SUBMITTED: "Order placed", ACCEPTED: "Accepted", PAYMENT_VERIFIED: "Payment confirmed", PREPARING: "Preparing", READY: "Ready", HANDED_OFF: "Handed over", COMPLETED: "Completed", PROMISE_CHANGED: "New ready time", TABLE_CHANGED: "Table changed", ISSUE_OPENED: "Problem opened", ISSUE_CLOSED: "Problem closed", ITEMS_REMOVED: "Items removed", REFUNDED: "Refunded", CANCELLED: "Cancelled", REJECTED: "Rejected", EXPIRED: "Expired", UPDATED: "Updated" };

function OrderDialog({ id, onClose, onChanged }: { id: string; onClose: () => void; onChanged: () => Promise<void> }) {
  const { can, tr, ts } = useAuth();
  const online = useOnline();
  const { data: o, error: loadError, reload } = useData<OrderView>(`/orders/${id}`, 5000);
  const [d, setD] = useState<Dialog | null>(null);
  const [intent, setIntent] = useState<IntentView | null>(null);
  const [receipt, setReceipt] = useState<ReceiptData | null>(null);
  const [receipt80, setReceipt80] = useState<Receipt80mmData | null>(null);
  const [done, setDone] = useState("");
  const act = useRun();
  const key = useOperationKey();
  if (!o) return <Modal open onClose={onClose} title="Order">{loadError ? <ErrorNote>{loadError}</ErrorNote> : <Empty>{tr("Loading data...")}</Empty>}</Modal>;

  const refresh = async () => { await reload(); await onChanged(); };
  const post = async (path: string, body?: unknown, k?: string) => { const r = await apiFetch(path, json("POST", body, k)); await refresh(); return r; };
  const move = (event: string, extra: object = {}) => post(`/orders/${id}/transitions`, { event, version: o.version, ...extra });
  const due = o.pay_state === "DUE_AT_COUNTER" && !["CANCELLED", "REJECTED", "EXPIRED"].includes(o.fulfillment);
  const live = intent ?? (o.payment && ["CREATED", "PENDING"].includes(o.payment.state) ? o.payment : null);
  const reason: FieldDef = { name: "reason", label: "Reason" };

  const takeCash = () => act.run(async () => {
    const shift = (await apiFetch<ShiftRow[]>(`/shifts?outlet_id=${o.outlet_id}`)).find((s) => s.mine && s.state === "OPEN" && s.currency === o.currency);
    if (!shift) throw new Error(tr("Open your drawer shift first (Drawer Shifts)."));
    setD({
      title: "Take cash", intro: `${tr("Total")}: ${money(o.total, o.currency)}`, submit: "Cash received", fields: [{ name: "received", label: "Cash received", type: "number", value: o.total }],
      go: async (v) => {
        try {
          const r = (await post(`/orders/${id}/cash`, { shift_id: shift.id, received: v.received, currency: o.currency }, key.get())) as { change: string };
          key.next();
          setDone(`${tr("Change to give back")}: ${money(r.change, o.currency)}`);
        } catch (e) {
          if (e instanceof ApiError && e.status > 0 && e.status < 500) key.next();
          throw e;
        }
      },
    });
  });
  const handOver = () => {
    if (o.mode === "PICKUP") return setD({ title: "Hand over", intro: "Ask the customer for the 6-digit pickup code.", submit: "Hand over", fields: [{ name: "code", label: "Pickup code" }], go: (v) => post(`/orders/${id}/release`, { mode: o.mode, code: v.code.trim() }) });
    void act.run(() => post(`/orders/${id}/release`, { mode: o.mode, table_id: o.table_id }));
  };
  const changeTable = () => act.run(async () => {
    const s = await apiFetch<{ tables: { id: string; label: string }[] }>(`/outlets/${o.outlet_id}/setup`);
    setD({ title: "Change table", fields: [{ name: "table_id", label: "Table", type: "select", options: s.tables.filter((t) => t.id !== o.table_id).map((t) => ({ value: t.id, label: t.label })) }, reason], go: (v) => move("CHANGE_TABLE", v) });
  });
  const process = can("orders", "process");
  const working = ["ACCEPTED", "PREPARING"].includes(o.fulfillment);

  return (
    <Modal open onClose={onClose} title={o.order_no} maxWidth="max-w-3xl">
      <div className="space-y-5">
        <div className="flex flex-wrap items-center gap-2">
          <Status value={o.fulfillment} /><Status value={o.pay_state} /><Badge tone="indigo">{<>{ts(o.mode)}{o.table && ` ${o.table}`}</>}</Badge><Badge>{<>{ts(o.source)}</>}</Badge>
          <span className="text-sm text-muted-foreground">{when(o.placed_at)}</span>
          {o.promise_at && <span className="text-sm khmer-safe">{tr("Ready around")} <b>{clockTime(o.promise_at)}</b></span>}
        </div>
        {(o.contact_name || o.contact_phone || o.note) && <p className="rounded-lg bg-muted/50 p-3 text-sm khmer-safe">{[o.contact_name, o.contact_phone].filter(Boolean).join(" · ")}{o.note && <span className="block">“{o.note}”</span>}</p>}
        <ErrorNote>{act.error}</ErrorNote>
        {done && <p role="status" className="rounded-lg bg-success-soft p-3 text-lg font-semibold text-success khmer-safe">{done}</p>}

        {o.issues?.filter((i) => i.state !== "CLOSED").map((i) => (
          <div key={i.id} className="rounded-lg border border-warning/40 bg-warning-soft/60 p-3 text-sm khmer-safe">
            <div className="flex items-center justify-between gap-2"><b>{ts(i.kind)}</b><Status value={i.state} /></div>
            <p>{i.reason}</p>
            {i.lines.map((x) => <p key={x.id} className="text-xs">{pick(x, "title")} × {x.qty}</p>)}
            {i.state === "AWAITING_CONSENT" && <p className="mt-1 text-xs">{tr("Waiting for the customer's answer on their order page.")}</p>}
            {process && <div className="mt-2 flex gap-2">{REMEDIES[i.kind]?.map(([remedy, label]) => <Button key={remedy} size="sm" variant="outline" onClick={() => setD({ title: label, submit: "Confirm", fields: [{ name: "reason", label: "What was done?" }], go: (v) => post(`/issues/${i.id}/resolve`, { version: i.version, remedy, reason: v.reason }) })}>{tr(label)}</Button>)}</div>}
          </div>
        ))}

        <ul className="divide-y divide-border rounded-lg border border-border px-4">
          {o.lines.map((x) => (
            <li key={x.id} className={cn("flex justify-between gap-3 py-2.5 text-sm", x.removed && "text-muted-foreground line-through")}>
              <span className="khmer-safe">{x.qty} × {pick(x, "title")} <span className="text-xs text-muted-foreground">{x.sku}</span>{detail(x) && <span className="block text-xs text-muted-foreground">{detail(x)}</span>}</span>
              <span className="tabular-nums">{money(x.net, o.currency)}</span>
            </li>
          ))}
          <li className="flex justify-between py-2.5 font-semibold"><span>{tr("Total")}</span><span className="tabular-nums">{money(o.total, o.currency)}</span></li>
        </ul>

        {live && <KhqrPanel key={live.id} intent={live} fetcher={apiFetch} onSettled={() => { setIntent(null); void refresh(); }} />}

        <div className="flex flex-wrap gap-2">
          {process && o.fulfillment === "SUBMITTED" && o.pay_state !== "AWAITING" && <Button disabled={act.busy || !online} onClick={() => setD({ title: "Accept order", submit: "Accept", fields: [{ name: "minutes", label: "Ready in (minutes)", type: "number", value: "15" }], go: (v) => move("ACCEPT", { minutes: Number(v.minutes) }) })}>{tr("Accept")}</Button>}
          {process && o.fulfillment === "SUBMITTED" && <Button variant="danger" disabled={act.busy || !online} onClick={() => setD({ title: "Reject order", intro: "A paid order is refunded after approval.", submit: "Reject", danger: true, fields: [reason], go: (v) => move("REJECT", v) })}>{tr("Reject")}</Button>}
          {process && o.fulfillment === "READY" && <Button disabled={act.busy || !online} onClick={handOver}>{o.mode === "TABLE" ? `${tr("Served at table")} ${o.table}` : tr("Hand over")}</Button>}
          {o.fulfillment === "READY" && o.mode === "PICKUP" && can("pos", "approve") && <Button variant="outline" onClick={() => setD({ title: "Release without code", intro: "Use this only when you know the customer. Your name and the reason are recorded.", submit: "Release", danger: true, fields: [reason], go: (v) => post(`/orders/${id}/release`, { mode: "PICKUP", override_reason: v.reason }) })}>{tr("Release without code")}</Button>}
          {due && !live && can("pos", "process") && <Button variant="outline" disabled={act.busy || !online} onClick={takeCash}>{tr("Take cash")}</Button>}
          {due && !live && can("payments", "create") && <Button variant="outline" disabled={act.busy || !online} onClick={() => act.run(async () => setIntent(await apiFetch<IntentView>(`/orders/${id}/khqr`, json("POST"))))}>{tr("Show KHQR")}</Button>}
          {can("orders", "update") && working && <Button variant="outline" onClick={() => setD({ title: "New ready time", fields: [{ name: "minutes", label: "Ready in (minutes)", type: "number", value: "15" }, reason], go: (v) => move("PROMISE", { minutes: Number(v.minutes), reason: v.reason }) })}>{tr("New ready time")}</Button>}
          {can("orders", "update") && o.mode === "TABLE" && ["SUBMITTED", "ACCEPTED", "PREPARING", "READY"].includes(o.fulfillment) && <Button variant="outline" disabled={act.busy} onClick={changeTable}>{tr("Change table")}</Button>}
          {can("orders", "cancel") && [...["ACCEPTED", "PREPARING", "READY"]].includes(o.fulfillment) && <Button variant="danger" disabled={act.busy || !online} onClick={() => setD({ title: "Cancel order", submit: "Cancel order", danger: true, fields: [reason], go: (v) => move("CANCEL", v) })}>{tr("Cancel order")}</Button>}
          {o.has_receipt && <Button variant="outline" disabled={act.busy} onClick={() => act.run(async () => setReceipt(await apiFetch<ReceiptData>(`/orders/${id}/receipt/print`, json("POST"))))}><Printer className="size-4" /> {tr("Receipt")}</Button>}
        </div>

        <div className="grid gap-4 text-sm sm:grid-cols-2">
          <div><p className="mb-1 font-medium khmer-safe">{tr("Stations")}</p>{o.tickets?.length ? o.tickets.map((t) => <p key={t.id} className="flex justify-between py-1"><span>{t.station}</span><Status value={t.state} /></p>) : <p className="text-muted-foreground">—</p>}
            {o.refunds?.map((r) => <p key={r.id} className="flex justify-between py-1 khmer-safe"><span>{tr("Refund")} {money(r.amount, o.currency)}</span><Status value={r.state} /></p>)}</div>
          <div><p className="mb-1 font-medium khmer-safe">{tr("History")}</p><ol className="space-y-1">{o.events?.map((e) => <li key={e.seq} className="text-xs khmer-safe"><span className="text-muted-foreground">{clockTime(e.at)}</span> {tr(EVENTS[e.kind] ?? e.kind)}{e.kind === "TABLE_CHANGED" && ` ${e.previous} → ${e.next}`}{e.reason && ` · ${e.reason}`}</li>)}</ol></div>
        </div>
      </div>
      {d && <FormModal title={d.title} intro={d.intro} submit={d.submit} danger={d.danger} fields={d.fields} onSubmit={d.go} onClose={() => setD(null)} />}
      {receipt && <Modal open onClose={() => setReceipt(null)} title="Receipt" maxWidth="max-w-sm"><ReceiptSlip r={receipt} /><div className="no-print mt-4 flex gap-2"><Button className="flex-1" onClick={() => window.print()}><Printer className="size-4" /> {tr("Print")}</Button><Button variant="secondary" onClick={async () => { const r80 = await apiFetch<Receipt80mmData>(`/orders/${id}/receipt`); setReceipt(null); setReceipt80(r80); }}>{tr("80mm Receipt")}</Button></div></Modal>}
      <Receipt80mmModal receipt={receipt80} onClose={() => setReceipt80(null)} />
    </Modal>
  );
}

function Orders() {
  const { tr, ts, can } = useAuth();
  const b = useBranch();
  const params = useSearchParams();
  const [tab, setTab] = useState(params.get("q") ? "all" : "open");
  const [typed, setTyped] = useState(params.get("q") ?? "");
  const [q, setQ] = useState(typed);
  const [id, setId] = useState<string | null>(null);
  useEffect(() => { const t = setTimeout(() => setQ(typed.trim()), 300); return () => clearTimeout(t); }, [typed]);
  const { data, error, reload } = useData<OrderView[]>(b ? `/orders?outlet_id=${b.id}&page_size=100${tab === "open" ? "&state=open" : ""}${q ? `&q=${encodeURIComponent(q)}` : ""}` : null, 5000);
  const issues = useData<(Issue & { order_no: string | null })[]>(b ? `/issues?outlet_id=${b.id}` : null, 10000);
  const [fix, setFix] = useState<Issue | null>(null);
  const [soundOn, setSoundOn] = useState(true);
  const seenOrdersRef = useRef<Set<string> | null>(null);
  useEffect(() => { setSoundOn(isSoundEnabled()); }, []);
  useEffect(() => {
    if (!data) return;
    const submittedIds = data.filter((o) => o.fulfillment === "SUBMITTED").map((o) => o.id);
    if (seenOrdersRef.current === null) {
      seenOrdersRef.current = new Set(submittedIds);
      return;
    }
    const hasNew = submittedIds.some((oid) => !seenOrdersRef.current!.has(oid));
    submittedIds.forEach((oid) => seenOrdersRef.current!.add(oid));
    if (hasNew) playOrderChime();
  }, [data]);
  if (!b) return <NoBranch />;
  const loose = issues.data?.filter((i) => !i.order_id) ?? [];
  return (
    <div className="space-y-5">
      <PageHeader
        title="Orders"
        subtitle="New orders appear by themselves. Accepting sends the work to the stations."
        action={
          <Button
            variant="secondary"
            className="h-9"
            onClick={() => {
              const next = !soundOn;
              setSoundOn(next);
              setSoundEnabled(next);
              if (next) playOrderChime();
            }}
          >
            {soundOn ? <Volume2 className="size-4 text-primary" /> : <VolumeX className="size-4 text-muted-foreground" />}
            {soundOn ? tr("Sound On") : tr("Sound Off")}
          </Button>
        }
      />
      <OfflineNote />
      <ErrorNote>{error}</ErrorNote>
      {loose.map((i) => <div key={i.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-warning/40 bg-warning-soft/60 p-3 text-sm khmer-safe"><span>{tr("Orders at risk")}: {i.reason}</span>{can("orders", "process") && <Button size="sm" variant="outline" onClick={() => setFix(i)}>{tr("Solved")}</Button>}</div>)}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs value={tab} onChange={setTab} items={[{ id: "open", label: "Open" }, { id: "all", label: "All" }]} />
        <div className="relative w-full max-w-xs"><Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" /><Input className="pl-9" placeholder={tr("Order number or name")} value={typed} onChange={(e) => setTyped(e.target.value)} /></div>
      </div>
      {data?.length === 0 && <Card><Empty>{tr("No orders here")}</Empty></Card>}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {data?.map((o) => (
          <button key={o.id} type="button" onClick={() => setId(o.id)} className={cn("cursor-pointer rounded-xl border bg-card p-4 text-left shadow-sm hover:border-primary/50", o.fulfillment === "SUBMITTED" && o.pay_state !== "AWAITING" ? "border-warning/60 ring-1 ring-warning/30" : "border-border")}>
            <div className="flex items-start justify-between gap-2"><b>{o.order_no}</b><Status value={o.fulfillment} /></div>
            <p className="mt-1 text-sm khmer-safe">{ts(o.mode)}{o.table && <b> {o.table}</b>}{o.contact_name && ` · ${o.contact_name}`} · <span className="text-muted-foreground">{clockTime(o.placed_at)}</span></p>
            <p className="mt-2 line-clamp-2 text-sm text-muted-foreground khmer-safe">{o.lines.filter((x) => !x.removed).map((x) => `${x.qty} × ${pick(x, "title")}`).join(", ")}</p>
            <div className="mt-3 flex items-center justify-between"><b className="tabular-nums">{money(o.total, o.currency)}</b><span className="flex gap-1">{o.exception_state === "OPEN" && <Badge tone="rose">Problem</Badge>}<Status value={o.pay_state} /></span></div>
          </button>
        ))}
      </div>
      {id && <OrderDialog key={id} id={id} onClose={() => setId(null)} onChanged={reload} />}
      {fix && <FormModal title="Solved" intro={fix.reason} submit="Confirm" fields={[{ name: "reason", label: "What was done?" }]} onClose={() => setFix(null)} onSubmit={async (v) => { await apiFetch(`/issues/${fix.id}/resolve`, json("POST", { version: fix.version, remedy: "DONE", reason: v.reason })); await issues.reload(); }} />}
    </div>
  );
}

export default function OrdersPage() {
  return <Suspense><Orders /></Suspense>;
}
