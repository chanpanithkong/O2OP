"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Check, Printer } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, FormModal, KhqrPanel, OfflineNote, ReceiptSlip, Status, useData, useOnline, useRun } from "@/components/kso";
import { PublicShell } from "@/components/public-shell";
import { Button, Card, Modal, cn } from "@/components/ui";
import { type IntentView, type OrderView, type ReceiptData, buyerFetch, clockTime, detail, json, money, pick } from "@/lib/kso";

const STEPS = ["SUBMITTED", "ACCEPTED", "PREPARING", "READY", "HANDED_OFF"];
const ENDED = ["REJECTED", "CANCELLED", "EXPIRED"];

export default function OrderPage() {
  const { slug, id } = useParams<{ slug: string; id: string }>();
  const { tr, ts } = useAuth();
  const online = useOnline();
  const { data: o, error: loadError, reload } = useData<OrderView>(`/orders/${id}`, 4000, buyerFetch);
  const { busy, error, run } = useRun();
  const [intent, setIntent] = useState<IntentView | null>(null);
  const [receipt, setReceipt] = useState<ReceiptData | null>(null);
  const [report, setReport] = useState(false);

  if (!o) return <PublicShell name="KampuShop">{loadError ? <ErrorNote>{loadError}</ErrorNote> : <Empty>{tr("Loading data...")}</Empty>}</PublicShell>;

  const ended = ENDED.includes(o.fulfillment);
  const at = o.fulfillment === "COMPLETED" ? STEPS.length : STEPS.indexOf(o.fulfillment);
  const live = intent ?? (o.payment && ["CREATED", "PENDING"].includes(o.payment.state) ? o.payment : null);
  const question = o.issues?.find((i) => i.state === "AWAITING_CONSENT");
  const act = (path: string, body: object) => run(async () => {
    await buyerFetch(path, json("POST", body));
    await reload();
  });
  const showQr = () => run(async () => setIntent(await buyerFetch<IntentView>(`/orders/${id}/khqr`, json("POST"))));

  return (
    <PublicShell name={pick(o.shop, "name")} sub={o.order_no}>
      <OfflineNote />
      <div className="space-y-4">
        <Card className="p-5">
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="text-xs text-muted-foreground khmer-safe">{tr("Order number")}</p>
              <p className="text-xl font-bold">{o.order_no}</p>
              <p className="text-sm text-muted-foreground khmer-safe">{pick(o, "outlet_name") || o.outlet}{o.table && ` · ${tr("Table")} ${o.table}`}</p>
            </div>
            <div className="space-y-1.5 text-right"><Status value={o.fulfillment} /><br /><Status value={o.pay_state} /></div>
          </div>
          {!ended && (
            <ol className="mt-5 flex" aria-label={tr("Progress")}>
              {STEPS.map((s, i) => (
                <li key={s} className="flex-1 text-center">
                  <span className={cn("mx-auto grid size-7 place-items-center rounded-full text-xs font-semibold", i <= at ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground")}>{i < at ? <Check className="size-4" /> : i + 1}</span>
                  <span className={cn("mt-1 block px-0.5 text-[11px] leading-tight khmer-safe", i === at ? "font-semibold" : "text-muted-foreground")}>{ts(s)}</span>
                </li>
              ))}
            </ol>
          )}
          {o.promise_at && ["ACCEPTED", "PREPARING"].includes(o.fulfillment) && <p className="mt-4 text-center text-sm khmer-safe">{tr("Ready around")} <b>{clockTime(o.promise_at)}</b></p>}
          {o.fulfillment === "EXPIRED" && <p className="mt-4 text-sm khmer-safe">{tr("No payment arrived in time, so the order was closed. If money left your account, show this page at the shop.")}</p>}
        </Card>

        <ErrorNote>{error}</ErrorNote>

        {question && (
          <Card className="border-warning/40 bg-warning-soft/50 p-5">
            <p className="font-semibold khmer-safe">{tr("Some items are missing. What should we do?")}</p>
            <ul className="my-3 text-sm khmer-safe">{question.lines.map((x) => <li key={x.id}>{pick(x, "title")} × {x.qty} · {money(x.net, o.currency)}</li>)}</ul>
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy || !online} onClick={() => act(`/issues/${question.id}/consent`, { version: question.version, choice: "REMOVE_ITEMS" })}>{tr("Continue without them")}</Button>
              <Button variant="outline" disabled={busy || !online} onClick={() => act(`/issues/${question.id}/consent`, { version: question.version, choice: "CANCEL_ORDER" })}>{tr("Cancel the order")}</Button>
            </div>
          </Card>
        )}

        {o.pickup_code && (
          <Card className="p-6 text-center">
            <p className="text-sm khmer-safe">{tr("Show this code to collect your order")}</p>
            <p className="mt-2 text-4xl font-bold tracking-[0.3em] tabular-nums">{o.pickup_code}</p>
          </Card>
        )}

        {!ended && live && <KhqrPanel key={live.id} intent={live} fetcher={buyerFetch} onSettled={() => { setIntent(null); void reload(); }} />}
        {!ended && !live && o.payment?.state === "VERIFYING" && <p className="text-center text-sm khmer-safe">{tr("Checking payment...")}</p>}
        {!ended && !live && o.pay_state === "DUE_AT_COUNTER" && (
          <Card className="p-5 text-center">
            <p className="text-sm khmer-safe">{tr("Please pay at the counter")}: <b>{money(o.total, o.currency)}</b></p>
            <button type="button" className="mt-2 cursor-pointer text-sm font-medium text-primary underline khmer-safe" disabled={busy || !online} onClick={showQr}>{tr("Pay with KHQR instead")}</button>
          </Card>
        )}

        <Card className="p-5">
          <ul className="divide-y divide-border">
            {o.lines.map((x) => (
              <li key={x.id} className={cn("flex justify-between gap-3 py-2.5 text-sm", x.removed && "text-muted-foreground line-through")}>
                <span className="khmer-safe">{x.qty} × {pick(x, "title")}{detail(x) && <span className="block text-xs text-muted-foreground">{detail(x)}</span>}</span>
                <span className="tabular-nums">{money(x.net, o.currency)}</span>
              </li>
            ))}
          </ul>
          <p className="mt-2 flex justify-between border-t border-border pt-3 font-semibold"><span>{tr("Total")}</span><span className="tabular-nums">{money(o.total, o.currency)}</span></p>
          {o.refunds?.map((r) => <p key={r.id} className="mt-2 flex items-center justify-between text-sm khmer-safe"><span>{tr("Refund")} {money(r.amount, o.currency)}</span><Status value={r.state} /></p>)}
        </Card>

        <div className="flex flex-wrap justify-center gap-2">
          {o.has_receipt && <Button variant="outline" disabled={busy} onClick={() => run(async () => setReceipt(await buyerFetch<ReceiptData>(`/orders/${id}/receipt`)))}>{tr("Receipt")}</Button>}
          {o.can_cancel && <Button variant="outline" disabled={busy || !online} onClick={() => window.confirm(tr("Cancel this order?")) && act(`/orders/${id}/transitions`, { event: "CANCEL", version: o.version })}>{tr("Cancel order")}</Button>}
          <Button variant="outline" onClick={() => setReport(true)}>{tr("Report a problem")}</Button>
          <Link href={`/s/${slug}?outlet=${o.outlet}`} className="inline-flex h-9 items-center rounded-lg border border-primary bg-primary px-3.5 text-sm font-medium text-primary-foreground khmer-safe">{tr("Order more")}</Link>
        </div>
      </div>

      {report && <FormModal title="Report a problem" submit="Send" fields={[{ name: "reason", label: "What went wrong?", type: "textarea" }]} onClose={() => setReport(false)}
        onSubmit={async (v) => { await buyerFetch(`/orders/${id}/issues`, json("POST", { kind: "OTHER", reason: v.reason })); await reload(); }} />}
      {receipt && (
        <Modal open onClose={() => setReceipt(null)} title="Receipt" maxWidth="max-w-sm">
          <ReceiptSlip r={receipt} />
          <Button className="no-print mt-4 w-full" variant="outline" onClick={() => window.print()}><Printer className="size-4" /> {tr("Print or save")}</Button>
        </Modal>
      )}
    </PublicShell>
  );
}
