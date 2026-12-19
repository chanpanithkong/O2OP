"use client";

import React, { useState } from "react";
import { Check, ExternalLink, Plus, X } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, type FieldDef, FormModal, Status, useData, useRun } from "@/components/kso";
import { Badge, Button, Card, PageHeader, Section, cn } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { json, pick } from "@/lib/kso";

interface Outlet { id: string; shop_id: string; code: string; name_km: string; name_en: string; province: string; khan: string; sangkat: string; address: string; phone: string; hours: Record<string, string[]>; cutoff_minutes: number; modes: string[]; currency: string; counter_tender: boolean; paused: boolean; pause_reason: string | null; version: number }
interface Shop { id: string; slug: string; name_km: string; name_en: string; publication: string; url: string; outlets: Outlet[] }
interface Ready { ready: boolean; checks: { key: string; label: string; ok: boolean }[]; khqr: Record<string, boolean> }
interface Receiver { id: string; provider: string; account: string; payee_name: string; currencies: string[]; state: string; requested_by: string; version: number }
interface Setup { outlet: Outlet; tables: { id: string; label: string }[]; stations: { id: string; code: string; name_km: string; name_en: string; kind: string; categories: string[] }[]; terminals: { id: string; device_ref: string; printer_profile: string; revoked: boolean }[]; receivers: Receiver[] }

const DAYS: [string, string][] = [["mon", "Monday"], ["tue", "Tuesday"], ["wed", "Wednesday"], ["thu", "Thursday"], ["fri", "Friday"], ["sat", "Saturday"], ["sun", "Sunday"]];
const hoursFields = (h?: Record<string, string[]>): FieldDef[] => DAYS.map(([d, label]) => ({ name: d, label, value: h ? (h[d] ? h[d].join("-") : "") : "07:00-21:00", optional: true, half: true }));
const readHours = (v: Record<string, string>) => Object.fromEntries(DAYS.filter(([d]) => v[d].trim()).map(([d]) => [d, v[d].split("-").map((x) => x.trim())]));
const modesOf = (v: Record<string, string>) => ["TABLE", "PICKUP"].filter((m) => v[m] === "1");

type Dialog = { title: string; intro?: string; submit?: string; danger?: boolean; fields: FieldDef[]; go: (v: Record<string, string>) => Promise<unknown> };

function OutletPanel({ id, onChanged }: { id: string; onChanged: () => Promise<void> }) {
  const { can, tr, ts, user } = useAuth();
  const { data: s, error, reload } = useData<Setup>(`/outlets/${id}/setup`);
  const [d, setD] = useState<Dialog | null>(null);
  const act = useRun();
  if (!s) return error ? <ErrorNote>{error}</ErrorNote> : <Empty>{tr("Loading data...")}</Empty>;
  const o = s.outlet;
  const edit = can("shops", "update");
  const post = (path: string, body?: unknown, method = "POST") => apiFetch(path, json(method, body));
  const done = async () => { await reload(); await onChanged(); };
  const ask = (x: Dialog) => setD({ ...x, go: async (v) => { await x.go(v); await done(); } });
  const station = (x?: Setup["stations"][0]) => ask({
    title: x ? "Edit station" : "Add station",
    fields: [
      { name: "code", label: "Code", value: x?.code, half: true, hint: "Capital letters, e.g. BAR" },
      { name: "kind", label: "Type", type: "select", value: x?.kind ?? "KITCHEN", options: ["KITCHEN", "BAR", "PACKING"].map((k) => ({ value: k, label: ts(k) })), half: true },
      { name: "name_km", label: "Name (Khmer)", value: x?.name_km, optional: true, half: true }, { name: "name_en", label: "Name (English)", value: x?.name_en, optional: true, half: true },
      { name: "categories", label: "Menu categories", value: x?.categories.join(", "), optional: true, hint: "Items of these categories are prepared here. Separate with commas." },
    ],
    go: (v) => post(x ? `/stations/${x.id}` : `/outlets/${id}/stations`, { ...v, code: x?.code ?? v.code, categories: v.categories.split(",").map((c) => c.trim()).filter(Boolean) }, x ? "PATCH" : "POST"),
  });

  return (
    <div className="space-y-4">
      <ErrorNote>{act.error}</ErrorNote>
      <Section title="Branch" actions={
        <div className="flex gap-2">
          {o.paused
            ? edit && <Button size="sm" disabled={act.busy} onClick={() => act.run(async () => { await post(`/outlets/${id}/reopen`); await done(); })}>{tr("Reopen")}</Button>
            : can("orders", "process") && <Button size="sm" variant="danger" onClick={() => ask({ title: "Pause new orders", intro: "Orders already accepted carry on. The counter can still sell.", submit: "Pause", danger: true, fields: [{ name: "reason", label: "Reason" }], go: (v) => post(`/outlets/${id}/pause`, v) })}>{tr("Pause new orders")}</Button>}
          {edit && <Button size="sm" variant="outline" onClick={() => ask({
            title: "Edit branch",
            intro: "Write hours like 07:00-21:00. Leave a day empty when closed.",
            fields: [
              { name: "name_km", label: "Name (Khmer)", value: o.name_km, half: true }, { name: "name_en", label: "Name (English)", value: o.name_en, half: true },
              { name: "address", label: "Address", value: o.address, optional: true }, { name: "phone", label: "Phone", value: o.phone, optional: true, half: true },
              { name: "cutoff_minutes", label: "Stop orders before closing (minutes)", type: "number", value: String(o.cutoff_minutes), half: true },
              ...hoursFields(o.hours),
              { name: "TABLE", label: "Order at the table", type: "checkbox", value: o.modes.includes("TABLE") ? "1" : "" }, { name: "PICKUP", label: "Pickup orders", type: "checkbox", value: o.modes.includes("PICKUP") ? "1" : "" },
              { name: "counter_tender", label: "Customers may pay at the counter", type: "checkbox", value: o.counter_tender ? "1" : "" },
            ],
            go: (v) => post(`/outlets/${id}`, { version: o.version, name_km: v.name_km, name_en: v.name_en, address: v.address, phone: v.phone, cutoff_minutes: Number(v.cutoff_minutes), hours: readHours(v), modes: modesOf(v), counter_tender: v.counter_tender === "1" }, "PATCH"),
          })}>{tr("Edit")}</Button>}
        </div>}>
        <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 khmer-safe">
          <div><dt className="text-xs text-muted-foreground">{tr("Address")}</dt><dd>{[o.address, o.sangkat, o.khan, o.province].filter(Boolean).join(", ")}</dd></div>
          <div><dt className="text-xs text-muted-foreground">{tr("Ways to order")}</dt><dd className="flex flex-wrap gap-1">{o.modes.map((m) => <Badge key={m} tone="indigo">{<>{ts(m)}</>}</Badge>)}</dd></div>
          <div className="sm:col-span-2"><dt className="text-xs text-muted-foreground">{tr("Opening hours")}</dt><dd>{DAYS.map(([k, l]) => `${tr(l)} ${o.hours[k]?.join("–") ?? tr("Closed")}`).join(" · ")}</dd></div>
          {o.paused && <div className="text-danger">{tr("Paused")}: {o.pause_reason}</div>}
        </dl>
      </Section>
      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Tables" actions={can("shops", "create") && <Button size="sm" variant="outline" onClick={() => ask({ title: "Add table", fields: [{ name: "label", label: "Table label", hint: "As printed on the table, e.g. T07" }], go: (v) => post(`/outlets/${id}/tables`, v) })}><Plus className="size-3.5" /> {tr("Add")}</Button>}>
          <div className="flex flex-wrap gap-1.5">{s.tables.map((x) => <Badge key={x.id}>{<>{x.label}</>}</Badge>)}{s.tables.length === 0 && <span className="text-sm text-muted-foreground khmer-safe">{tr("No tables")}</span>}</div>
        </Section>
        <Section title="Stations" actions={can("shops", "create") && <Button size="sm" variant="outline" onClick={() => station()}><Plus className="size-3.5" /> {tr("Add")}</Button>}>
          <ul className="space-y-2 text-sm khmer-safe">{s.stations.map((x) => <li key={x.id} className="flex items-center justify-between gap-2"><span><b className="font-medium">{pick(x, "name") || x.code}</b> · {ts(x.kind)}<span className="block text-xs text-muted-foreground">{x.categories.join(", ") || tr("Everything else")}</span></span>{edit && <Button size="sm" variant="ghost" onClick={() => station(x)}>{tr("Edit")}</Button>}</li>)}</ul>
        </Section>
        <Section title="Till terminals" actions={can("shops", "create") && <Button size="sm" variant="outline" onClick={() => ask({ title: "Add terminal", fields: [{ name: "device_ref", label: "Terminal name", hint: "e.g. POS-2" }, { name: "printer_profile", label: "Printer", type: "select", options: ["80MM", "58MM", "NONE"].map((p) => ({ value: p, label: p })) }], go: (v) => post(`/outlets/${id}/terminals`, v) })}><Plus className="size-3.5" /> {tr("Add")}</Button>}>
          <ul className="space-y-2 text-sm">{s.terminals.map((x) => <li key={x.id} className="flex items-center justify-between gap-2"><span className={cn(x.revoked && "text-muted-foreground line-through")}>{x.device_ref} · {x.printer_profile}</span>{edit && !x.revoked && <Button size="sm" variant="ghost" onClick={() => ask({ title: "Remove terminal", intro: "It cannot sell any more. Past sales stay.", submit: "Remove", danger: true, fields: [{ name: "reason", label: "Reason" }], go: (v) => post(`/terminals/${x.id}/revoke`, v) })}>{tr("Remove")}</Button>}</li>)}</ul>
        </Section>
        {can("receivers") && (
          <Section title="KHQR receiving account" description="A change works only after a second person approves it" actions={can("receivers", "create") && <Button size="sm" variant="outline" onClick={() => ask({ title: "Request receiving account", fields: [{ name: "account_ref", label: "Account or Bakong ID" }, { name: "payee_name", label: "Payee name", hint: "Latin letters, up to 25, as bank apps show it" }, { name: "currency", label: "Currency", type: "select", value: o.currency, options: ["KHR", "USD"].map((c) => ({ value: c, label: c })) }], go: (v) => post(`/outlets/${id}/receivers`, { account_ref: v.account_ref, payee_name: v.payee_name, currencies: [v.currency] }) })}>{tr("Request change")}</Button>}>
            <ul className="space-y-3 text-sm">{s.receivers.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-2">
                <span>{r.payee_name} · {r.account} · {r.currencies.join(", ")}</span>
                <span className="flex items-center gap-2"><Status value={r.state} />
                  {r.state === "PENDING" && can("receivers", "approve") && r.requested_by !== user?.id && [true, false].map((approve) => <Button key={String(approve)} size="sm" variant={approve ? "primary" : "danger"} onClick={() => ask({ title: approve ? "Approve receiving account" : "Reject receiving account", intro: `${r.payee_name} · ${r.account}`, submit: "Confirm", danger: !approve, fields: [{ name: "reason", label: "How did you check it?" }], go: (v) => post(`/receivers/${r.id}/decision`, { version: r.version, approve, reason: v.reason }) })}>{tr(approve ? "Approve" : "Reject")}</Button>)}
                </span>
              </li>
            ))}{s.receivers.length === 0 && <li className="text-muted-foreground khmer-safe">{tr("No account yet, so KHQR is off here")}</li>}</ul>
          </Section>
        )}
      </div>
      {d && <FormModal title={d.title} intro={d.intro} submit={d.submit} danger={d.danger} fields={d.fields} onSubmit={d.go} onClose={() => setD(null)} />}
    </div>
  );
}

function ShopCard({ shop, reload }: { shop: Shop; reload: () => Promise<void> }) {
  const { can, tr, activeBranchId, reloadBranches } = useAuth();
  const ready = useData<Ready>(`/shops/${shop.id}/readiness`);
  const [open, setOpen] = useState(shop.outlets.find((o) => o.id === activeBranchId)?.id ?? shop.outlets[0]?.id ?? "");
  const [add, setAdd] = useState(false);
  const act = useRun();
  const changed = async () => { await Promise.all([reload(), ready.reload(), reloadBranches()]); };
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><h2 className="text-lg font-semibold khmer-safe">{pick(shop, "name")}</h2><a href={`/s/${shop.slug}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm text-primary hover:underline">{shop.url} <ExternalLink className="size-3.5" /></a></div>
          <div className="flex items-center gap-2"><Status value={shop.publication} />{shop.publication === "DRAFT" && can("shops", "manage") && <Button size="sm" disabled={!ready.data?.ready || act.busy} onClick={() => act.run(async () => { await apiFetch(`/shops/${shop.id}/publish`, json("POST")); await changed(); })}>{tr("Publish shop")}</Button>}</div>
        </div>
        <ErrorNote className="mt-3">{act.error}</ErrorNote>
        {shop.publication === "DRAFT" && <ul className="mt-4 grid gap-2 text-sm sm:grid-cols-2 khmer-safe">{ready.data?.checks.map((c) => <li key={c.key} className="flex items-center gap-2">{c.ok ? <Check className="size-4 text-success" /> : <X className="size-4 text-danger" />}{tr(c.label)}</li>)}</ul>}
        <div className="mt-4 flex flex-wrap gap-2">
          {shop.outlets.map((o) => <Button key={o.id} size="sm" variant={open === o.id ? "primary" : "outline"} onClick={() => setOpen(o.id)}>{o.code} · {pick(o, "name") || o.sangkat}</Button>)}
          {can("shops", "create") && <Button size="sm" variant="outline" onClick={() => setAdd(true)}><Plus className="size-3.5" /> {tr("Add branch")}</Button>}
        </div>
      </Card>
      {open && <OutletPanel key={open} id={open} onChanged={changed} />}
      {add && <FormModal title="Add branch" submit="Create" intro="Write hours like 07:00-21:00. Leave a day empty when closed." fields={[
        { name: "code", label: "Branch code", hint: "2 to 12 capital letters or numbers, e.g. PP01", half: true }, { name: "currency", label: "Currency", type: "select", options: ["KHR", "USD"].map((c) => ({ value: c, label: c })), half: true },
        { name: "name_km", label: "Name (Khmer)", half: true }, { name: "name_en", label: "Name (English)", half: true },
        { name: "province", label: "Province or capital", half: true }, { name: "khan", label: "Khan or district", half: true }, { name: "sangkat", label: "Sangkat or commune", half: true }, { name: "phone", label: "Phone", optional: true, half: true },
        { name: "address", label: "Address", optional: true }, ...hoursFields(),
        { name: "TABLE", label: "Order at the table", type: "checkbox" }, { name: "PICKUP", label: "Pickup orders", type: "checkbox", value: "1" },
      ]} onClose={() => setAdd(false)} onSubmit={async (v) => {
        const o = await apiFetch<Outlet>("/outlets", json("POST", { shop_id: shop.id, code: v.code, currency: v.currency, name_km: v.name_km, name_en: v.name_en, province: v.province, khan: v.khan, sangkat: v.sangkat, phone: v.phone, address: v.address, hours: readHours(v), modes: modesOf(v) }));
        await changed();
        setOpen(o.id);
      }} />}
    </div>
  );
}

export default function ShopsPage() {
  const { tr } = useAuth();
  const { data, error, reload } = useData<Shop[]>("/shops");
  return (
    <div className="space-y-6">
      <PageHeader title="Shops & Branches" subtitle="Opening hours, tables, stations, tills and the KHQR account" />
      <ErrorNote>{error}</ErrorNote>
      {data?.length === 0 && <Card><Empty>{tr("No shop yet. Send a merchant application first.")}</Empty></Card>}
      {data?.map((s) => <ShopCard key={s.id} shop={s} reload={reload} />)}
    </div>
  );
}
