"use client";

import React, { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { CircleAlert, MapPin, Minus, Plus, WifiOff } from "lucide-react";
import { type BranchOption, useAuth } from "@/components/auth-provider";
import { Badge, Button, Card, Input, Modal, Select, cn, statusTone } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { type IntentView, type ModifierGroup, type ReceiptData, detail, money, pick, qrImage } from "@/lib/kso";

type Fetcher = <T>(path: string, options?: RequestInit) => Promise<T>;

// ------------------------------------------------------------------------------------------------ hooks
/** The branch a console page works on: the one in the top bar, or the first one this person has duty at. */
export function useBranch(): BranchOption | null {
  const { branches, activeBranchId } = useAuth();
  return branches.find((b) => b.id === activeBranchId) ?? branches[0] ?? null;
}

const onlineSub = (fn: () => void) => {
  window.addEventListener("online", fn);
  window.addEventListener("offline", fn);
  return () => {
    window.removeEventListener("online", fn);
    window.removeEventListener("offline", fn);
  };
};
/** Selling, paying and releasing stop while offline; nothing is queued in the browser. */
export const useOnline = () => useSyncExternalStore(onlineSub, () => navigator.onLine, () => true);

/** Load a path, optionally again every `poll` milliseconds while the tab is visible. A slow old answer never replaces a newer one. */
export function useData<T>(path: string | null, poll = 0, fetcher: Fetcher = apiFetch) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const turn = useRef(0);
  const reload = useCallback(async () => {
    if (!path) return;
    const mine = ++turn.current;
    try {
      const d = await fetcher<T>(path);
      if (mine === turn.current) {
        setData(d);
        setError("");
      }
    } catch (e) {
      if (mine === turn.current) setError(e instanceof Error ? e.message : String(e));
    }
  }, [path, fetcher]);
  useEffect(() => {
    turn.current++;
    setData(null);
    void reload();
    if (!poll) return;
    const t = setInterval(() => document.visibilityState === "visible" && void reload(), poll);
    return () => clearInterval(t);
  }, [reload, poll]);
  return { data, setData, error, reload };
}

/** Run one action at a time and keep its error for the screen. */
export function useRun() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);
  const run = useCallback(async (fn: () => Promise<unknown>): Promise<boolean> => {
    if (lock.current) return false;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      await fn();
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return false;
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }, []);
  return { busy, error, setError, run };
}

/**
 * One key per intended operation. After a lost answer the same key is sent again, so the server returns the first
 * result instead of doing it twice. Call `next()` once the outcome is known.
 */
export function useOperationKey() {
  const key = useRef("");
  return {
    get: () => (key.current ||= crypto.randomUUID()),
    next: () => {
      key.current = "";
    },
  };
}

// ------------------------------------------------------------------------------------------------ small pieces
export function ErrorNote({ children, className }: { children?: React.ReactNode; className?: string }) {
  if (!children) return null;
  return (
    <div role="alert" className={cn("flex items-start gap-2 rounded-lg border border-danger/25 bg-danger-soft/70 px-3.5 py-2.5 text-sm text-danger khmer-safe", className)}>
      <CircleAlert className="mt-0.5 size-4 shrink-0" />
      <span>{children}</span>
    </div>
  );
}

export function OfflineNote() {
  const { tr } = useAuth();
  if (useOnline()) return null;
  return (
    <div role="status" className="mb-4 flex items-center gap-2 rounded-lg border border-warning/30 bg-warning-soft px-3.5 py-2.5 text-sm text-warning khmer-safe">
      <WifiOff className="size-4" /> {tr("You are offline. Sales, payments and handovers are paused until the connection is back.")}
    </div>
  );
}

export function NoBranch() {
  const { tr } = useAuth();
  return (
    <Card className="p-10 text-center text-sm text-muted-foreground khmer-safe">
      <MapPin className="mx-auto mb-2 size-5" />
      {tr("You have no branch yet. Ask the shop owner for a duty, or create a branch first.")}
    </Card>
  );
}

export function Status({ value }: { value: string }) {
  const { ts } = useAuth();
  return <Badge tone={statusTone(value)} dot>{<>{ts(value)}</>}</Badge>;
}

export function Empty({ children }: { children?: React.ReactNode }) {
  const { t } = useAuth();
  return <p className="px-4 py-10 text-center text-sm text-muted-foreground khmer-safe">{children ?? t.common.empty}</p>;
}

export function Tabs({ value, onChange, items }: { value: string; onChange: (v: string) => void; items: { id: string; label: string; count?: number }[] }) {
  const { tr } = useAuth();
  return (
    <div className="flex flex-wrap gap-2" role="tablist">
      {items.map((i) => (
        <Button key={i.id} size="sm" role="tab" aria-selected={value === i.id} variant={value === i.id ? "primary" : "outline"} onClick={() => onChange(i.id)}>
          {tr(i.label)}
          {i.count ? <span className="rounded-full bg-foreground/10 px-1.5 text-[11px] tabular-nums">{i.count}</span> : null}
        </Button>
      ))}
    </div>
  );
}

export function Table({ head, children, empty }: { head: string[]; children: React.ReactNode; empty?: boolean }) {
  const { tr } = useAuth();
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border text-xs font-semibold text-muted-foreground khmer-safe">
            {head.map((h, i) => <th key={i} className="px-3 py-2.5 font-semibold whitespace-nowrap">{h && tr(h)}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">{children}</tbody>
      </table>
      {empty && <Empty />}
    </div>
  );
}
export const TD = "px-3 py-2.5 align-middle";

export function Stepper({ value, onChange, min = 0, max = 999 }: { value: number; onChange: (n: number) => void; min?: number; max?: number }) {
  const { tr } = useAuth();
  const b = "grid size-9 cursor-pointer place-items-center rounded-lg border border-input bg-card hover:bg-accent disabled:opacity-40";
  return (
    <div className="inline-flex items-center gap-1">
      <button type="button" className={b} aria-label={tr("Less")} disabled={value <= min} onClick={() => onChange(value - 1)}><Minus className="size-4" /></button>
      <span className="w-8 text-center font-semibold tabular-nums">{value}</span>
      <button type="button" className={b} aria-label={tr("More")} disabled={value >= max} onClick={() => onChange(value + 1)}><Plus className="size-4" /></button>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ form in a dialog
export interface FieldDef {
  name: string;
  label: string;
  type?: "text" | "number" | "password" | "email" | "tel" | "time" | "datetime-local" | "textarea" | "select" | "checkbox";
  options?: { value: string; label: string }[];
  value?: string;
  optional?: boolean;
  hint?: string;
  half?: boolean;
}

export function FormModal({ title, intro, fields, submit = "Save", danger, onSubmit, onClose, children }: {
  title: string; intro?: string; fields: FieldDef[]; submit?: string; danger?: boolean; onSubmit: (v: Record<string, string>) => Promise<unknown>; onClose: () => void; children?: React.ReactNode;
}) {
  const { tr, t } = useAuth();
  const [v, setV] = useState<Record<string, string>>(() => Object.fromEntries(fields.map((f) => [f.name, f.value ?? (f.type === "select" && !f.optional ? f.options?.[0]?.value ?? "" : "")])));
  const { busy, error, run } = useRun();
  const set = (n: string, x: string) => setV((o) => ({ ...o, [n]: x }));
  return (
    <Modal open onClose={onClose} title={title} maxWidth="max-w-lg">
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await run(() => onSubmit(v))) onClose();
        }}
      >
        {intro && <p className="text-sm text-muted-foreground khmer-safe">{tr(intro)}</p>}
        {children}
        <div className="grid grid-cols-2 gap-4">
          {fields.map((f) => {
            const id = `f-${f.name}`;
            if (f.type === "checkbox")
              return (
                <label key={f.name} className="col-span-2 flex items-center gap-2 text-sm khmer-safe">
                  <input type="checkbox" className="size-4 accent-[var(--primary)]" checked={v[f.name] === "1"} onChange={(e) => set(f.name, e.target.checked ? "1" : "")} /> {tr(f.label)}
                </label>
              );
            return (
              <div key={f.name} className={cn("grid content-start gap-1.5", f.half ? "col-span-1" : "col-span-2")}>
                <label htmlFor={id} className="text-sm font-medium khmer-safe">{tr(f.label)}{f.optional && <span className="font-normal text-muted-foreground"> ({tr("optional")})</span>}</label>
                {f.type === "select" ? (
                  <Select id={id} value={v[f.name]} onChange={(e) => set(f.name, e.target.value)}>
                    {f.optional && <option value="">—</option>}
                    {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </Select>
                ) : f.type === "textarea" ? (
                  <textarea id={id} required={!f.optional} rows={3} value={v[f.name]} onChange={(e) => set(f.name, e.target.value)} className="w-full rounded-lg border border-input bg-card px-3 py-2 text-sm shadow-sm focus:border-ring focus:outline-none" />
                ) : (
                  <Input id={id} type={f.type === "number" ? "text" : f.type ?? "text"} inputMode={f.type === "number" ? "decimal" : undefined} required={!f.optional} value={v[f.name]} onChange={(e) => set(f.name, e.target.value)} />
                )}
                {f.hint && <p className="text-xs text-muted-foreground khmer-safe">{tr(f.hint)}</p>}
              </div>
            );
          })}
        </div>
        <ErrorNote>{error}</ErrorNote>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>{t.common.cancel}</Button>
          <Button type="submit" variant={danger ? "danger" : "primary"} disabled={busy}>{tr(submit)}</Button>
        </div>
      </form>
    </Modal>
  );
}

// ------------------------------------------------------------------------------------------------ item options
export function optionsValid(groups: ModifierGroup[], chosen: string[]): boolean {
  return groups.every((g) => {
    const n = chosen.filter((c) => c.startsWith(`${g.group_code}:`)).length;
    return n >= g.min_count && n <= g.max_count;
  });
}

export function OptionPicker({ groups, chosen, onChange, currency }: { groups: ModifierGroup[]; chosen: string[]; onChange: (c: string[]) => void; currency: string }) {
  const { tr } = useAuth();
  const toggle = (g: ModifierGroup, code: string) => {
    const ref = `${g.group_code}:${code}`;
    if (chosen.includes(ref)) return onChange(chosen.filter((c) => c !== ref));
    const mine = chosen.filter((c) => c.startsWith(`${g.group_code}:`));
    const rest = chosen.filter((c) => !c.startsWith(`${g.group_code}:`));
    onChange([...rest, ...(g.max_count === 1 ? [] : mine.slice(-(g.max_count - 1))), ref]);
  };
  return (
    <div className="space-y-4">
      {groups.map((g) => (
        <fieldset key={g.group_code}>
          <legend className="mb-2 text-sm font-medium khmer-safe">
            {pick(g, "name") || g.group_code}{" "}
            <span className={cn("text-xs font-normal", g.min_count ? "text-danger" : "text-muted-foreground")}>{g.min_count ? tr("Required") : tr("Optional")}</span>
          </legend>
          <div className="flex flex-wrap gap-2">
            {g.choices.filter((c) => c.active !== false).map((c) => {
              const on = chosen.includes(`${g.group_code}:${c.code}`);
              const extra = typeof c.price === "string" ? c.price : c.price?.[currency] ?? "0";
              return (
                <button key={c.code} type="button" aria-pressed={on} onClick={() => toggle(g, c.code)} className={cn("min-h-11 cursor-pointer rounded-lg border px-3.5 py-2 text-sm khmer-safe", on ? "border-primary bg-accent font-medium text-accent-foreground" : "border-input bg-card hover:bg-muted/60")}>
                  {pick(c, "name")}
                  {Number(extra) > 0 && <span className="ml-1.5 text-xs text-muted-foreground">+{money(extra, currency)}</span>}
                </button>
              );
            })}
          </div>
        </fieldset>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ KHQR
/** Shows the live code and follows the server's own state. Only the server decides whether money arrived. */
export function KhqrPanel({ intent, fetcher, onSettled }: { intent: IntentView; fetcher: Fetcher; onSettled: (s: IntentView) => void }) {
  const { tr } = useAuth();
  const [s, setS] = useState(intent);
  const [left, setLeft] = useState(intent.seconds_left);
  const { busy, error, run } = useRun();
  const done = useRef(onSettled);
  done.current = onSettled;
  const check = useCallback(async () => {
    const n = await fetcher<IntentView>(`/payments/${intent.id}/status`);
    setS(n);
    setLeft(n.seconds_left);
    if (!["CREATED", "PENDING", "VERIFYING"].includes(n.state)) done.current(n);
  }, [fetcher, intent.id]);
  useEffect(() => {
    const poll = setInterval(() => void check().catch(() => undefined), 2500);
    const tick = setInterval(() => setLeft((x) => Math.max(0, x - 1)), 1000);
    return () => {
      clearInterval(poll);
      clearInterval(tick);
    };
  }, [check]);
  const open = Boolean(s.qr) && left > 0;
  return (
    <div className="mx-auto w-full max-w-xs text-center">
      <div className="overflow-hidden rounded-2xl border border-border bg-white text-black shadow-sm">
        <div className="bg-[#e1232e] py-2.5 text-lg font-bold tracking-widest text-white">KHQR</div>
        <div className="px-5 pt-4 text-left">
          <p className="text-sm">{s.payee}</p>
          <p className="text-2xl font-bold tabular-nums">{money(s.amount, s.currency)}</p>
        </div>
        <div className="m-5 mt-3 grid aspect-square place-items-center border-t border-dashed border-neutral-300 pt-4">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          {open ? <img src={qrImage(s.qr!)} alt={tr("KHQR payment code")} className="size-full" /> : <p className="px-4 text-sm text-neutral-600 khmer-safe">{tr("This code is closed. We are still checking with the bank, please do not pay again.")}</p>}
        </div>
      </div>
      <p className="mt-3 text-sm khmer-safe" aria-live="polite">
        {open ? <>{tr("Scan with your bank app")} · <b className="tabular-nums">{Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</b></> : tr("Checking payment...")}
      </p>
      {s.sandbox && open && (
        <div className="mt-3 rounded-lg border border-dashed border-warning/50 bg-warning-soft p-3 text-xs text-warning">
          <p className="mb-2 khmer-safe">{tr("Test bank: no real money moves.")}</p>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => run(async () => { await fetcher(`/sandbox/payments/${intent.id}`, { method: "POST", body: "{}" }); await check(); })}>{tr("Pretend to pay")}</Button>
        </div>
      )}
      <ErrorNote className="mt-3 text-left">{error}</ErrorNote>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ receipt
/** 80 mm slip in both languages. Amounts come from the saved receipt, not from today's prices. */
export function ReceiptSlip({ r }: { r: ReceiptData }) {
  const c = r.content;
  const row = (km: string, en: string, v: string | null, strong = false) =>
    v === null ? null : <div className={cn("flex justify-between gap-2", strong && "text-[15px] font-bold")}><span>{km} / {en}</span><span className="tabular-nums whitespace-nowrap">{money(v, c.currency)}</span></div>;
  return (
    <div className="print-area mx-auto w-[302px] bg-white p-4 text-[12px] leading-relaxed text-black">
      <div className="text-center">
        <p className="text-[15px] font-bold">{c.shop_km}</p>
        <p>{c.shop_en}</p>
        <p>{c.outlet_km || c.outlet} · {c.outlet_en || c.outlet}</p>
        {c.address && <p>{c.address}</p>}
        {c.phone && <p>{c.phone}</p>}
        {r.copy && <p className="mt-1 border border-black py-0.5 font-bold">ច្បាប់ចម្លង / COPY</p>}
      </div>
      <div className="my-2 border-y border-dashed border-black py-1.5">
        <p>លេខ / No. <b>{c.order_no}</b></p>
        <p>{c.time}{c.table && <> · តុ / Table <b>{c.table}</b></>}</p>
      </div>
      {c.lines.map((x, i) => (
        <div key={i} className="mb-1.5">
          <p>{x.title_km}</p>
          <p className="text-[11px]">{x.title_en}</p>
          {detail(x) && <p className="text-[11px]">{detail(x)}</p>}
          <div className="flex justify-between"><span>{x.qty} × {money(x.unit_price, c.currency)}</span><span className="tabular-nums">{money(x.gross, c.currency)}</span></div>
        </div>
      ))}
      <div className="mt-2 space-y-0.5 border-t border-dashed border-black pt-1.5">
        {Number(c.discount) > 0 && row("បញ្ចុះតម្លៃ", "Discount", c.discount)}
        {Number(c.tax) > 0 && row("ពន្ធ", "Tax", c.tax)}
        {row("សរុប", "Total", c.total, true)}
        {c.received !== null && Number(c.received) > 0 && row("ទទួល", "Received", c.received)}
        {c.change !== null && row("អាប់", "Change", c.change)}
        {c.tenders.map((t, i) => <p key={i}>{t.method} {t.ref}</p>)}
      </div>
      <p className="mt-3 text-center">អរគុណ! / Thank you!</p>
    </div>
  );
}
