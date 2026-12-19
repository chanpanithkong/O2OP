"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { Printer, ScanBarcode, Trash2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, KhqrPanel, NoBranch, OfflineNote, OptionPicker, ReceiptSlip, Stepper, optionsValid, useBranch, useData, useOnline, useOperationKey, useRun } from "@/components/kso";
import { Button, Card, Input, Modal, PageHeader, cn } from "@/components/ui";
import { ApiError, apiFetch } from "@/lib/api";
import { type Basket, type IntentView, type ModifierGroup, type ReceiptData, detail, json, money, pick } from "@/lib/kso";

interface Sku { id: string; code: string; barcode: string | null; attributes: Record<string, string>; sellable: boolean; active: boolean; price: string | null; available: string | null; visible: boolean; suspended: boolean; currency: string }
interface Product { id: string; title_km: string; title_en: string; category: string; visibility: string; modifiers: ModifierGroup[]; skus: Sku[] }
interface Shift { id: string; number: string; mine: boolean; state: string; currency: string }
interface SaleResult { order_id: string; order_no: string; total: string; currency: string; pay_state: string; fulfillment: string; change: string | null; intent_id: string | null }
interface Line { id: string; sku_id: string; qty: number; options: string[] }

export default function PosPage() {
  const { can, tr } = useAuth();
  const online = useOnline();
  const b = useBranch();
  const list = useData<Product[]>(b ? `/products?outlet_id=${b.id}&page_size=100&visibility=VISIBLE` : null, 20000);
  const shifts = useData<Shift[]>(b ? `/shifts?outlet_id=${b.id}` : null);
  const shift = shifts.data?.find((s) => s.mine && s.state === "OPEN" && s.currency === b?.currency);
  const [cat, setCat] = useState("");
  const [q, setQ] = useState("");
  const [lines, setLines] = useState<Line[]>([]);
  const [choose, setChoose] = useState<{ p: Product; sku: Sku; options: string[] } | null>(null);
  const [totals, setTotals] = useState<Basket | null>(null);
  const [discount, setDiscount] = useState({ amount: "", reason: "" });
  const [cash, setCash] = useState<string | null>(null);
  const [sale, setSale] = useState<SaleResult | null>(null);
  const [intent, setIntent] = useState<IntentView | null>(null);
  const [receipt, setReceipt] = useState<ReceiptData | null>(null);
  const act = useRun();
  const key = useOperationKey();
  const scan = useRef<HTMLInputElement>(null);

  const body = useMemo(() => lines.map((l) => ({ sku_id: l.sku_id, qty: l.qty, options: l.options })), [lines]);
  const setError = act.setError;
  const currency = b?.currency ?? "KHR";
  useEffect(() => {
    setTotals(null);
    if (!b || body.length === 0) return;
    let live = true;
    const t = setTimeout(() => {
      apiFetch<Basket>("/pos/quote", json("POST", { outlet_id: b.id, currency, lines: body, discount: discount.amount || "0" }))
        .then((d) => live && setTotals(d)).catch((e) => live && setError(e.message));
    }, 200);
    return () => { live = false; clearTimeout(t); };
  }, [b, body, currency, discount.amount, setError]);

  if (!b) return <NoBranch />;

  const products = list.data ?? [];
  const sellable = (p: Product) => p.skus.filter((s) => s.active && s.sellable && s.price !== null);
  const shown = products.filter((p) => (!cat || p.category === cat) && sellable(p).length > 0 && (!q || `${p.title_km} ${p.title_en} ${p.skus.map((s) => s.code).join(" ")}`.toLowerCase().includes(q.toLowerCase())));
  const add = (sku: Sku, options: string[]) => {
    key.next();
    setLines((v) => {
      const same = v.find((l) => l.sku_id === sku.id && l.options.join() === options.join());
      return same ? v.map((l) => (l === same ? { ...l, qty: l.qty + 1 } : l)) : [...v, { id: crypto.randomUUID(), sku_id: sku.id, qty: 1, options }];
    });
  };
  const tap = (p: Product, sku?: Sku) => {
    const s = sku ?? sellable(p)[0];
    if ((sellable(p).length > 1 && !sku) || p.modifiers.length > 0) setChoose({ p, sku: s, options: [] });
    else add(s, []);
  };
  const onScan = (e: React.FormEvent) => {
    e.preventDefault();
    const code = q.trim().toLowerCase();
    if (!code) return;
    for (const p of products) {
      const s = sellable(p).find((x) => x.code.toLowerCase() === code || x.barcode?.toLowerCase() === code);
      if (s) { tap(p, s); setQ(""); return; }
    }
    if (shown.length === 1) { tap(shown[0]); setQ(""); } else act.setError(tr("No item with that code"));
  };
  const change = (fn: (v: Line[]) => Line[]) => { key.next(); setLines(fn); };
  const reset = () => { setLines([]); setDiscount({ amount: "", reason: "" }); setSale(null); setIntent(null); setCash(null); setReceipt(null); key.next(); void list.reload(); scan.current?.focus(); };

  const sell = (tender: "CASH" | "KHQR") => act.run(async () => {
    if (!shift || !totals) return;
    try {
      const r = await apiFetch<SaleResult>("/pos/sales", json("POST", { shift_id: shift.id, lines: body, tender, expected_total: totals.total, received: tender === "CASH" ? cash : null, discount: discount.amount || "0", discount_reason: discount.reason || null }, key.get()));
      key.next();
      setCash(null);
      setSale(r);
      if (r.intent_id) setIntent(await apiFetch<IntentView>(`/payments/${r.intent_id}/status`));
    } catch (e) {
      if (e instanceof ApiError && e.status > 0 && e.status < 500) {
        key.next();
        if (e.status === 409) setLines((v) => [...v]); // price or stock moved: ask for fresh totals
      }
      throw e;
    }
  });
  const printIt = () => act.run(async () => setReceipt(await apiFetch<ReceiptData>(`/orders/${sale!.order_id}/receipt/print`, json("POST"))));
  const total = totals?.total ?? "0";
  const quick = currency === "KHR" ? ["10000", "20000", "50000", "100000"] : ["5", "10", "20", "50"];

  return (
    <div className="space-y-4">
      <PageHeader title="Counter Sales" subtitle={shift ? `${tr("Drawer")} ${shift.number}` : undefined} />
      <OfflineNote />
      {shifts.data && !shift && <ErrorNote>{tr("Open your drawer before selling.")} <Link href="/shifts" className="font-semibold underline">{tr("Drawer Shifts")}</Link></ErrorNote>}
      <ErrorNote>{list.error}</ErrorNote>
      <div className="grid items-start gap-5 lg:grid-cols-[1fr_380px]">
        <div className="space-y-3">
          <form onSubmit={onScan} className="relative">
            <ScanBarcode className="pointer-events-none absolute top-1/2 left-3 size-5 -translate-y-1/2 text-muted-foreground" />
            <Input ref={scan} className="h-12 pl-10 text-base" placeholder={tr("Scan a barcode or search")} value={q} onChange={(e) => setQ(e.target.value)} autoFocus />
          </form>
          <div className="flex flex-wrap gap-2">{["", ...new Set(products.filter((p) => sellable(p).length).map((p) => p.category))].map((c) => <Button key={c} size="sm" variant={cat === c ? "primary" : "outline"} onClick={() => setCat(c)}>{c ? tr(c) : tr("All")}</Button>)}</div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
            {shown.map((p) => {
              const s = sellable(p)[0];
              const out = sellable(p).every((x) => !x.visible);
              return (
                <button key={p.id} type="button" disabled={out} onClick={() => tap(p)} className={cn("min-h-24 cursor-pointer rounded-xl border border-border bg-card p-3 text-left shadow-sm hover:border-primary/50 disabled:cursor-not-allowed disabled:opacity-50")}>
                  <span className="line-clamp-2 block text-sm font-medium khmer-safe">{pick(p, "title")}</span>
                  <span className="mt-1 block text-sm font-semibold tabular-nums">{money(s.price, currency)}</span>
                  <span className="text-xs text-muted-foreground khmer-safe">{out ? tr("Sold out") : s.available !== null && sellable(p).length === 1 ? tr("{n} left", { n: s.available }) : ""}</span>
                </button>
              );
            })}
          </div>
          {list.data && shown.length === 0 && <Empty>{tr("Nothing found")}</Empty>}
        </div>

        <Card className="sticky top-20 p-4">
          {lines.length === 0 ? <Empty>{tr("Tap an item to start a sale")}</Empty> : (
            <ul className="max-h-[40vh] divide-y divide-border overflow-y-auto">
              {lines.map((l, i) => {
                const x = totals?.lines.find((y) => y.key === String(i));
                const p = products.find((y) => y.skus.some((s) => s.id === l.sku_id));
                return (
                  <li key={l.id} className="flex items-center justify-between gap-2 py-2.5">
                    <span className="min-w-0 flex-1 text-sm khmer-safe">{x ? pick(x, "title") : pick(p, "title")}{x && detail(x) && <span className="block text-xs text-muted-foreground">{detail(x)}</span>}<span className="block tabular-nums">{x?.problem ? <b className="text-danger">{tr("Not enough left")}</b> : money(x?.gross, currency)}</span></span>
                    <Stepper value={l.qty} min={1} onChange={(n) => change((v) => v.map((y) => (y.id === l.id ? { ...y, qty: n } : y)))} />
                    <button type="button" aria-label={tr("Remove")} className="grid size-9 cursor-pointer place-items-center text-muted-foreground hover:text-danger" onClick={() => change((v) => v.filter((y) => y.id !== l.id))}><Trash2 className="size-4" /></button>
                  </li>
                );
              })}
            </ul>
          )}
          {can("pos", "approve") && lines.length > 0 && (
            <div className="mt-3 grid grid-cols-2 gap-2"><Input inputMode="decimal" placeholder={tr("Discount")} value={discount.amount} onChange={(e) => { key.next(); setDiscount({ ...discount, amount: e.target.value.replace(/[^\d.]/g, "") }); }} /><Input placeholder={tr("Reason")} value={discount.reason} onChange={(e) => { key.next(); setDiscount({ ...discount, reason: e.target.value }); }} /></div>
          )}
          <div className="mt-3 border-t border-border pt-3">
            {totals && Number(totals.tax) > 0 && <p className="flex justify-between text-sm text-muted-foreground"><span>{tr("Tax")}</span><span>{money(totals.tax, currency)}</span></p>}
            <p className="flex items-baseline justify-between"><span className="khmer-safe">{tr("Total")}</span><b className="text-3xl tabular-nums">{money(total, currency)}</b></p>
          </div>
          <ErrorNote className="mt-3">{act.error}</ErrorNote>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <Button size="lg" disabled={!shift || !totals || totals.problems.length > 0 || act.busy || !online} onClick={() => { act.setError(""); setCash(total); }}>{tr("Cash")}</Button>
            <Button size="lg" variant="outline" disabled={!shift || !totals || totals.problems.length > 0 || act.busy || !online} onClick={() => sell("KHQR")}>KHQR</Button>
          </div>
        </Card>
      </div>

      {choose && (
        <Modal open onClose={() => setChoose(null)} title={pick(choose.p, "title")} maxWidth="max-w-md">
          <div className="space-y-4">
            {sellable(choose.p).length > 1 && <div className="flex flex-wrap gap-2">{sellable(choose.p).map((s) => <Button key={s.id} variant={s.id === choose.sku.id ? "primary" : "outline"} disabled={!s.visible} onClick={() => setChoose({ ...choose, sku: s })}>{detail(s) || s.code} · {money(s.price, currency)}</Button>)}</div>}
            <OptionPicker groups={choose.p.modifiers} chosen={choose.options} onChange={(options) => setChoose({ ...choose, options })} currency={currency} />
            <Button size="lg" className="w-full" disabled={!optionsValid(choose.p.modifiers, choose.options) || !choose.sku.visible} onClick={() => { add(choose.sku, choose.options); setChoose(null); }}>{tr("Add")}</Button>
          </div>
        </Modal>
      )}
      {cash !== null && !sale && (
        <Modal open onClose={() => setCash(null)} title="Cash" maxWidth="max-w-sm">
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void sell("CASH"); }}>
            <p className="text-center text-3xl font-bold tabular-nums">{money(total, currency)}</p>
            <label className="grid gap-1.5 text-sm font-medium khmer-safe">{tr("Cash received")}<Input className="h-12 text-lg" inputMode="decimal" autoFocus value={cash} onChange={(e) => { key.next(); setCash(e.target.value.replace(/[^\d.]/g, "")); }} required /></label>
            <div className="grid grid-cols-4 gap-2">{quick.map((x) => <Button key={x} type="button" size="sm" variant="outline" onClick={() => { key.next(); setCash(x); }}>{money(x, currency)}</Button>)}</div>
            <ErrorNote>{act.error}</ErrorNote>
            <Button type="submit" size="lg" className="w-full" disabled={act.busy || !online || Number(cash) < Number(total)}>{tr("Finish sale")}</Button>
          </form>
        </Modal>
      )}
      {sale && (
        <Modal open onClose={reset} title={sale.order_no} maxWidth="max-w-sm">
          <div className="space-y-4 text-center">
            {intent ? <KhqrPanel intent={intent} fetcher={apiFetch} onSettled={async (s) => { setIntent(null); setSale({ ...sale, pay_state: s.pay_state ?? s.state, fulfillment: s.fulfillment ?? sale.fulfillment }); }} /> : sale.pay_state === "VERIFIED" ? (
              <>
                <p className="text-lg font-semibold text-success khmer-safe">{tr("Paid")}</p>
                {sale.change !== null && <div className="rounded-xl bg-muted p-4"><p className="text-sm khmer-safe">{tr("Change to give back")}</p><p className="text-4xl font-bold tabular-nums">{money(sale.change, currency)}</p></div>}
                {sale.fulfillment !== "COMPLETED" && <p className="text-sm khmer-safe">{tr("Sent to the kitchen. Hand it over from the order page when ready.")}</p>}
                {receipt ? <ReceiptSlip r={receipt} /> : null}
                <Button variant="outline" className="no-print w-full" disabled={act.busy} onClick={() => (receipt ? window.print() : printIt())}><Printer className="size-4" /> {tr(receipt ? "Print" : "Receipt")}</Button>
              </>
            ) : <ErrorNote>{tr("The payment did not arrive. Nothing was sold.")}</ErrorNote>}
            <ErrorNote>{act.error}</ErrorNote>
            {!intent && <Button size="lg" className="no-print w-full" onClick={reset}>{tr("Next customer")}</Button>}
          </div>
        </Modal>
      )}
    </div>
  );
}
