"use client";

import React, { useEffect, useRef, useState } from "react";
import { Check, ScanLine, TriangleAlert, Volume2, VolumeX } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, NoBranch, OfflineNote, Tabs, useBranch, useData, useOnline, useRun } from "@/components/kso";
import { Badge, Button, Card, Input, Modal, PageHeader, cn } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { type OptionName, clockTime, detail, json, pick } from "@/lib/kso";
import { isSoundEnabled, playOrderChime, setSoundEnabled } from "@/lib/sound";

interface Station { id: string; code: string; name_km: string; name_en: string; kind: string; open: number }
interface Line { id: string; order_line_id: string; title_km: string; title_en: string; sku: string; attributes: Record<string, string>; options: OptionName[]; qty: string; checked: string }
interface Ticket { id: string; order_id: string; order_no: string; mode: string; table: string | null; state: string; version: number; due_at: string | null; operator: string | null; operator_id: string | null; note: string | null; exception: boolean; lines: Line[] }

function TicketCard({ t, pack, now, onChanged }: { t: Ticket; pack: boolean; now: number; onChanged: () => Promise<void> }) {
  const { user, can, tr, ts } = useAuth();
  const online = useOnline();
  const [ticks, setTicks] = useState<string[]>([]);
  const [code, setCode] = useState("");
  const [short, setShort] = useState<string[] | null>(null);
  const [why, setWhy] = useState("");
  const { busy, error, run } = useRun();
  const mine = t.state === "WORKING" && t.operator_id === user?.id;
  const mayWork = can("kitchen", "process");
  const left = t.due_at ? Math.round((new Date(t.due_at).getTime() - now) / 60000) : null;
  const ok = (x: Line) => (pack ? Number(x.checked) >= Number(x.qty) : ticks.includes(x.id));
  const all = t.lines.every(ok);
  const post = (path: string, body: object) => run(async () => { await apiFetch(path, json("POST", body)); await onChanged(); });
  return (
    <Card className={cn("flex flex-col p-4", left !== null && left < 0 && "border-danger/60 ring-1 ring-danger/30")}>
      <div className="flex items-start justify-between gap-2">
        <div><p className="text-lg font-bold">{t.order_no.split("-").slice(-1)[0]}<span className="ml-2 text-xs font-normal text-muted-foreground">{t.order_no}</span></p><p className="text-sm khmer-safe">{ts(t.mode)}{t.table && <b className="ml-1 text-base">{t.table}</b>}</p></div>
        <div className="text-right text-sm"><p>{clockTime(t.due_at)}</p>{left !== null && <Badge tone={left < 0 ? "rose" : left < 5 ? "amber" : "slate"}>{<>{left < 0 ? tr("{n} min late", { n: -left }) : tr("{n} min left", { n: left })}</>}</Badge>}</div>
      </div>
      {t.note && <p className="mt-2 rounded-lg bg-warning-soft px-3 py-2 text-sm khmer-safe">{t.note}</p>}
      {t.exception && <p className="mt-2 flex items-center gap-1.5 text-sm text-danger khmer-safe"><TriangleAlert className="size-4" /> {tr("This order has an open problem")}</p>}
      <ul className="my-3 flex-1 space-y-1.5">
        {t.lines.map((x) => (
          <li key={x.id}>
            <button type="button" disabled={!mine || pack} aria-pressed={ok(x)} onClick={() => setTicks((v) => (v.includes(x.id) ? v.filter((i) => i !== x.id) : [...v, x.id]))} className={cn("flex min-h-12 w-full items-center gap-3 rounded-lg border px-3 py-2 text-left", mine && !pack && "cursor-pointer", ok(x) ? "border-success/40 bg-success-soft" : "border-border bg-muted/30")}>
              <b className="w-8 shrink-0 text-xl tabular-nums">{x.qty}</b>
              <span className="min-w-0 flex-1 khmer-safe"><span className="font-medium">{pick(x, "title")}</span>{detail(x) && <span className="block text-sm font-medium text-primary">{detail(x)}</span>}{pack && <span className="block text-xs text-muted-foreground">{x.sku} · {x.checked}/{x.qty}</span>}</span>
              {ok(x) && <Check className="size-5 shrink-0 text-success" />}
            </button>
          </li>
        ))}
      </ul>
      <ErrorNote className="mb-2">{error}</ErrorNote>
      {mine && pack && !all && (
        <form className="mb-2 flex gap-2" onSubmit={(e) => { e.preventDefault(); void post(`/tickets/${t.id}/scan`, { code: code.trim() }); setCode(""); }}>
          <Input className="h-11" autoFocus placeholder={tr("Scan or type the code")} value={code} onChange={(e) => setCode(e.target.value)} required />
          <Button type="submit" className="h-11" aria-label={tr("Check")} disabled={busy || !online}><ScanLine className="size-5" /></Button>
        </form>
      )}
      {t.state === "QUEUED" && mayWork && <Button size="lg" disabled={busy || !online} onClick={() => post(`/tickets/${t.id}/claim`, { version: t.version })}>{tr("Start")}</Button>}
      {t.state === "WORKING" && !mine && <p className="rounded-lg bg-info-soft px-3 py-2 text-center text-sm text-info khmer-safe">{tr("In work")}: {t.operator}</p>}
      {mine && (
        <div className="flex gap-2">
          <Button size="lg" variant="outline" aria-label={tr("Item missing")} onClick={() => { setShort([]); setWhy(""); }}><TriangleAlert className="size-5" /></Button>
          <Button size="lg" className="flex-1" disabled={busy || !online || !all} onClick={() => post(`/tickets/${t.id}/complete`, { version: t.version, checked_lines: t.lines.map((x) => x.id) })}>{tr(pack ? "Packed" : "Done")}</Button>
        </div>
      )}
      {short && (
        <Modal open onClose={() => setShort(null)} title="Item missing" maxWidth="max-w-md">
          <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); await post(`/orders/${t.order_id}/issues`, { kind: "SHORTAGE", line_ids: short, reason: why }); setShort(null); }}>
            <p className="text-sm text-muted-foreground khmer-safe">{tr("The customer decides: continue without these items, or cancel.")}</p>
            {t.lines.map((x) => <label key={x.id} className="flex items-center gap-2 text-sm khmer-safe"><input type="checkbox" className="size-5" checked={short.includes(x.order_line_id)} onChange={(e) => setShort(e.target.checked ? [...short, x.order_line_id] : short.filter((i) => i !== x.order_line_id))} />{x.qty} × {pick(x, "title")}</label>)}
            <Input placeholder={tr("Reason")} value={why} onChange={(e) => setWhy(e.target.value)} minLength={3} required />
            <Button type="submit" variant="danger" disabled={busy || short.length === 0}>{tr("Ask the customer")}</Button>
          </form>
        </Modal>
      )}
    </Card>
  );
}

export default function KitchenPage() {
  const { tr } = useAuth();
  const b = useBranch();
  const stations = useData<Station[]>(b ? `/stations?outlet_id=${b.id}` : null, 10000);
  const [picked, setPicked] = useState("");
  useEffect(() => setPicked(localStorage.getItem("kso.station") ?? ""), []);
  const s = stations.data?.find((x) => x.id === picked) ?? stations.data?.[0];
  const { data, error, reload } = useData<Ticket[]>(s ? `/stations/${s.id}/tickets` : null, 3000);
  const [now, setNow] = useState(() => Date.now());
  const [soundOn, setSoundOn] = useState(true);
  const seenTicketsRef = useRef<Set<string> | null>(null);
  useEffect(() => { setSoundOn(isSoundEnabled()); }, []);
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 15000); return () => clearInterval(t); }, []);
  useEffect(() => {
    if (!data) return;
    const queuedIds = data.filter((t) => t.state === "QUEUED").map((t) => t.id);
    if (seenTicketsRef.current === null) {
      seenTicketsRef.current = new Set(queuedIds);
      return;
    }
    const hasNew = queuedIds.some((tid) => !seenTicketsRef.current!.has(tid));
    queuedIds.forEach((tid) => seenTicketsRef.current!.add(tid));
    if (hasNew) playOrderChime();
  }, [data]);
  if (!b) return <NoBranch />;
  return (
    <div className="space-y-5">
      <PageHeader
        title="Kitchen & Packing"
        subtitle="Oldest promise first. The first person to press Start owns the ticket."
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
      <ErrorNote>{stations.error || error}</ErrorNote>
      <Tabs value={s?.id ?? ""} onChange={(v) => { setPicked(v); localStorage.setItem("kso.station", v); }} items={(stations.data ?? []).map((x) => ({ id: x.id, label: pick(x, "name") || x.code, count: x.open }))} />
      {data?.length === 0 && <Card><Empty>{tr("No tickets. All caught up.")}</Empty></Card>}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{data?.map((t) => <TicketCard key={t.id} t={t} pack={s?.kind === "PACKING"} now={now} onChanged={async () => { await Promise.all([reload(), stations.reload()]); }} />)}</div>
    </div>
  );
}
