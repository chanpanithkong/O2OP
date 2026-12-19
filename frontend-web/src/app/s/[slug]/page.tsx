"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { ClipboardList, ImageOff, Search, ShoppingBasket, Trash2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, OfflineNote, OptionPicker, Status, Stepper, optionsValid, useData, useOnline, useOperationKey, useRun } from "@/components/kso";
import { PublicShell } from "@/components/public-shell";
import { Badge, Button, Card, Input, Modal, Select, cn } from "@/components/ui";
import { ApiError, getApiBase } from "@/lib/api";
import { type Basket, type ShopItem, buyerFetch, clearBuyer, detail, json, money, photo, pick, savedVisit, setBuyer, telegramSignIn, when } from "@/lib/kso";

interface PublicOutlet { id: string; code: string; name_km: string; name_en: string; address: string; currency: string; open: boolean; paused: boolean; modes: string[]; tenders: string[]; cursor: number; hours: Record<string, string[]> }
interface Shopfront { slug: string; name_km: string; name_en: string; accent: string | null; outlets: PublicOutlet[] }
interface CatalogPage { items: ShopItem[]; categories: string[]; currency: string; stock_cursor: number; next_cursor: string | null }
type Cart = Basket & { id: string; version: number; status: string; visit_id: string | null };
interface Quote { id: string; mode: string; table_id: string | null; table: string | null; due: string; currency: string; expires_at: string; tenders: string[]; basket: Basket }

const PROBLEMS: Record<string, string> = { SOLD_OUT: "Sold out", NOT_ENOUGH: "Not enough left", NOT_FOUND: "No longer sold", OPTION_CHANGED: "Options changed, please add it again" };
const MODES: Record<string, string> = { TABLE: "At my table", PICKUP: "Pick up" };
const TENDERS: Record<string, string> = { KHQR: "Pay now with KHQR", COUNTER: "Pay at the counter" };

function ItemModal({ item, currency, onClose, onAdd }: { item: ShopItem; currency: string; onClose: () => void; onAdd: (sku: string, qty: number, options: string[]) => Promise<void> }) {
  const { tr } = useAuth();
  const [sku, setSku] = useState(item.skus[0]);
  const [qty, setQty] = useState(1);
  const [options, setOptions] = useState<string[]>([]);
  const { busy, error, run } = useRun();
  const missing = !optionsValid(item.modifiers, options);
  return (
    <Modal open onClose={onClose} title={pick(item, "title")} maxWidth="max-w-md">
      <div className="space-y-5">
        {item.image_ref && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={photo(item.image_ref)} alt="" className="max-h-56 w-full rounded-xl object-cover" />
        )}
        {pick(item, "description") && <p className="text-sm text-muted-foreground khmer-safe">{pick(item, "description")}</p>}
        {item.skus.length > 1 && (
          <div className="flex flex-wrap gap-2">
            {item.skus.map((s) => (
              <button key={s.id} type="button" aria-pressed={s.id === sku.id} onClick={() => setSku(s)} className={cn("min-h-11 cursor-pointer rounded-lg border px-3.5 py-2 text-sm khmer-safe", s.id === sku.id ? "border-primary bg-accent font-medium" : "border-input bg-card")}>
                {detail(s) || s.code} <span className="ml-1 text-xs text-muted-foreground">{money(s.price, currency)}</span>
              </button>
            ))}
          </div>
        )}
        <OptionPicker groups={item.modifiers} chosen={options} onChange={setOptions} currency={currency} />
        <ErrorNote>{error}</ErrorNote>
        <div className="flex items-center justify-between gap-3">
          <Stepper value={qty} onChange={setQty} min={1} max={99} />
          <Button size="lg" className="flex-1" disabled={busy || missing} onClick={async () => (await run(() => onAdd(sku.id, qty, options))) && onClose()}>
            {missing ? tr("Choose the required options") : tr("Add to basket")}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

function PhoneSignIn({ onDone }: { onDone: () => void }) {
  const { tr } = useAuth();
  const [phone, setPhone] = useState("");
  const [c, setC] = useState<{ challenge_id: string; dev_code?: string } | null>(null);
  const [code, setCode] = useState("");
  const { busy, error, run } = useRun();
  return (
    <form
      className="space-y-3 rounded-xl border border-border p-4"
      onSubmit={(e) => {
        e.preventDefault();
        void run(async () => {
          if (!c) return setC(await buyerFetch("/auth/otp", json("POST", { phone })));
          const d = await buyerFetch<{ access_token: string; refresh_token: string }>("/auth/verify", json("POST", { challenge_id: c.challenge_id, code }));
          setBuyer(d.access_token, d.refresh_token);
          onDone();
        });
      }}
    >
      <p className="text-sm khmer-safe">{tr("Sign in with your phone to keep your orders on any device. It is optional.")}</p>
      {!c ? <Input type="tel" placeholder={tr("012 345 678")} aria-label={tr("Phone")} value={phone} onChange={(e) => setPhone(e.target.value)} required /> : (
        <>
          <Input inputMode="numeric" maxLength={6} placeholder={tr("6-digit code")} aria-label={tr("6-digit code")} value={code} onChange={(e) => setCode(e.target.value)} required />
          {c.dev_code && <p className="text-xs text-warning">{tr("Development code")}: <b>{c.dev_code}</b></p>}
        </>
      )}
      <ErrorNote>{error}</ErrorNote>
      <Button type="submit" variant="outline" disabled={busy}>{c ? tr("Sign in") : tr("Send code")}</Button>
    </form>
  );
}

function MyOrders({ onClose }: { onClose: () => void }) {
  const { tr } = useAuth();
  const { data, error, reload } = useData<{ id: string; order_no: string; shop_slug: string; shop_km: string; shop_en: string; total: string; currency: string; fulfillment: string; placed_at: string }[]>("/my/orders", 0, buyerFetch);
  const me = useData<{ verified: boolean; phone: string | null; name: string | null; session_id: string | null }>("/auth/buyer/me", 0, buyerFetch);
  return (
    <Modal open onClose={onClose} title="My orders" maxWidth="max-w-md">
      <div className="space-y-4">
        <ErrorNote>{error}</ErrorNote>
        {data?.length === 0 && <Empty>{tr("No orders yet")}</Empty>}
        <ul className="divide-y divide-border">
          {data?.map((o) => (
            <li key={o.id}>
              <Link href={`/s/${o.shop_slug}/o/${o.id}`} className="flex items-center justify-between gap-3 py-3">
                <span><b className="text-sm">{o.order_no}</b><span className="block text-xs text-muted-foreground khmer-safe">{pick(o, "shop")} · {when(o.placed_at)}</span></span>
                <span className="text-right text-sm">{money(o.total, o.currency)}<span className="mt-1 block"><Status value={o.fulfillment} /></span></span>
              </Link>
            </li>
          ))}
        </ul>
        {me.data && !me.data.verified && <PhoneSignIn onDone={() => { void me.reload(); void reload(); }} />}
        {me.data?.verified && (
          <div className="flex items-center justify-between text-sm">
            <span>{me.data.phone ?? me.data.name}</span>
            <Button size="sm" variant="outline" onClick={async () => {
              if (me.data?.session_id) await buyerFetch(`/sessions/${me.data.session_id}/revoke`, json("POST")).catch(() => undefined);
              clearBuyer();
              void me.reload();
              void reload();
            }}>{tr("Sign Out")}</Button>
          </div>
        )}
      </div>
    </Modal>
  );
}

function Storefront() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const search = useSearchParams();
  const { tr } = useAuth();
  const online = useOnline();
  const front = useData<Shopfront>(`/shops/${slug}/storefront`, 60000, buyerFetch);
  const shop = front.data;
  const outlet = shop?.outlets.find((o) => o.code === search.get("outlet")) ?? shop?.outlets[0] ?? null;
  const [visit, setVisit] = useState<ReturnType<typeof savedVisit>>(null);
  const [q, setQ] = useState("");
  const [typed, setTyped] = useState("");
  const [category, setCategory] = useState("");
  const list = useData<CatalogPage>(outlet ? `/shops/${slug}/catalog?outlet=${outlet.code}&limit=100${q ? `&q=${encodeURIComponent(q)}` : ""}` : null, 0, buyerFetch);
  const [item, setItem] = useState<ShopItem | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [open, setOpen] = useState(false);
  const [mine, setMine] = useState(false);
  const [mode, setMode] = useState("");
  const [tender, setTender] = useState("");
  const [contact, setContact] = useState({ name: "", phone: "", note: "" });
  const [quote, setQuote] = useState<Quote | null>(null);
  const { busy, error, setError, run } = useRun();
  const key = useOperationKey();
  const outletId = outlet?.id;

  useEffect(() => void telegramSignIn().catch(() => undefined), []);
  useEffect(() => {
    const t = setTimeout(() => setQ(typed.trim()), 300);
    return () => clearTimeout(t);
  }, [typed]);

  // Bring back the basket of this branch after a reload.
  useEffect(() => {
    if (!outletId) return;
    setVisit(savedVisit(outletId));
    setCart(null);
    setQuote(null);
    const id = localStorage.getItem(`kso.cart.${outletId}`);
    let live = true;
    if (id)
      buyerFetch<Cart>(`/carts/${id}`)
        .then((c) => live && (c.status === "ACTIVE" ? setCart(c) : localStorage.removeItem(`kso.cart.${outletId}`)))
        .catch((e) => e instanceof ApiError && e.status === 404 && localStorage.removeItem(`kso.cart.${outletId}`));
    return () => {
      live = false;
    };
  }, [outletId]);

  // Stock changes arrive as hints; the list is read again from the server.
  const reload = list.reload;
  const cursor = outlet?.cursor ?? 0;
  useEffect(() => {
    if (!outletId) return;
    const es = new EventSource(`${getApiBase()}/availability/stream?outlet_id=${outletId}&after=${cursor}`);
    let t: ReturnType<typeof setTimeout>;
    es.onmessage = () => {
      clearTimeout(t);
      t = setTimeout(() => void reload(), 400);
    };
    return () => {
      clearTimeout(t);
      es.close();
    };
    // The browser resumes from the last event id by itself; a new cursor must not reopen the stream.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [outletId, reload]);

  const modes = useMemo(() => (outlet?.modes ?? []).filter((m) => m !== "TABLE" || visit?.table), [outlet, visit]);
  const chosenMode = modes.includes(mode) ? mode : modes[0] ?? "";
  const tenders = outlet?.tenders ?? [];
  const chosenTender = tenders.includes(tender) ? tender : tenders[0] ?? "";

  const ensureCart = useCallback(async (): Promise<Cart> => {
    if (cart && (cart.visit_id ?? null) === (visit?.visit_id ?? cart.visit_id ?? null)) return cart;
    const make = (v: string | null) => buyerFetch<Cart>("/carts", json("POST", { outlet_id: outletId, visit_id: v }));
    const c = await make(visit?.visit_id ?? null).catch((e) => {
      if (!(e instanceof ApiError) || e.status !== 404 || !visit) throw e;
      setVisit(null); // the scan belongs to another sign-in; the customer can scan again
      return make(null);
    });
    localStorage.setItem(`kso.cart.${outletId}`, c.id);
    setCart(c);
    return c;
  }, [cart, visit, outletId]);

  const putLine = async (line: string, sku_id: string, qty: number, options: string[]) => {
    const c = await ensureCart();
    setCart(await buyerFetch<Cart>(`/carts/${c.id}/lines/${line}`, json("PUT", { sku_id, qty, options })));
    setQuote(null);
  };

  const review = () => run(async () => {
    const c = await ensureCart();
    setQuote(await buyerFetch<Quote>("/quotes", json("POST", { cart_id: c.id, version: c.version, mode: chosenMode })));
  });

  const order = () => run(async () => {
    if (!quote || !outletId) return;
    try {
      const r = await buyerFetch<{ order_id: string }>("/checkout", json("POST", {
        quote_id: quote.id, tender: chosenTender, accepted_total: quote.due, table_id: quote.table_id,
        contact_name: contact.name || null, contact_phone: contact.phone || null, note: contact.note || null,
      }, key.get()));
      key.next();
      localStorage.removeItem(`kso.cart.${outletId}`);
      router.push(`/s/${slug}/o/${r.order_id}`);
    } catch (e) {
      // Without an answer the same key is sent again, so a second tap cannot order twice.
      if (e instanceof ApiError && e.status > 0 && e.status < 500) {
        key.next();
        if (e.status === 409) {
          setQuote(null);
          if (cart) await buyerFetch<Cart>(`/carts/${cart.id}`).then(setCart).catch(() => undefined);
        }
      }
      throw e;
    }
  });

  if (front.error && !shop) return <PublicShell name="KampuShop"><ErrorNote>{front.error}</ErrorNote></PublicShell>;
  if (!shop || !outlet) return <PublicShell name="KampuShop"><Empty>{tr("Opening the menu...")}</Empty></PublicShell>;

  const items = (list.data?.items ?? []).filter((i) => !category || i.category === category);
  const count = cart?.lines.length ?? 0;
  const view: Basket | null = quote?.basket ?? cart;

  return (
    <PublicShell
      name={pick(shop, "name")}
      sub={[pick(outlet, "name") || outlet.code, visit?.table && `${tr("Table")} ${visit.table.label}`].filter(Boolean).join(" · ")}
      accent={shop.accent}
      actions={<Button size="sm" variant="outline" aria-label={tr("My orders")} onClick={() => setMine(true)}><ClipboardList className="size-4" /></Button>}
    >
      <OfflineNote />
      {shop.outlets.length > 1 && !visit?.table && (
        <div className="mb-4">
          <Select aria-label={tr("Branch")} value={outlet.code} onChange={(e) => router.replace(`/s/${slug}?outlet=${e.target.value}`)}>
            {shop.outlets.map((o) => <option key={o.id} value={o.code}>{pick(o, "name") || o.code}</option>)}
          </Select>
        </div>
      )}
      {!outlet.open && <ErrorNote className="mb-4">{outlet.paused ? tr("This branch has paused new orders for now.") : tr("This branch is closed right now. You can look at the menu.")}</ErrorNote>}

      <div className="relative mb-3">
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input className="h-11 pl-9" placeholder={tr("Search the menu")} aria-label={tr("Search the menu")} value={typed} onChange={(e) => setTyped(e.target.value)} />
      </div>
      <div className="mb-4 flex gap-2 overflow-x-auto pb-1">
        {["", ...(list.data?.categories ?? [])].map((c) => (
          <button key={c} type="button" aria-pressed={category === c} onClick={() => setCategory(c)} className={cn("h-9 shrink-0 cursor-pointer rounded-full border px-4 text-sm khmer-safe", category === c ? "border-primary bg-primary text-primary-foreground" : "border-border bg-card")}>{c ? tr(c) : tr("All")}</button>
        ))}
      </div>
      <ErrorNote className="mb-4">{list.error}</ErrorNote>

      <ul className="grid gap-3 sm:grid-cols-2">
        {items.map((i) => (
          <li key={i.id}>
            <button type="button" onClick={() => setItem(i)} className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-border bg-card p-3 text-left shadow-sm hover:border-primary/40">
              {i.image_ref
                // eslint-disable-next-line @next/next/no-img-element
                ? <img src={photo(i.image_ref)} alt="" loading="lazy" className="size-20 shrink-0 rounded-lg object-cover" />
                : <span className="grid size-20 shrink-0 place-items-center rounded-lg bg-muted text-muted-foreground"><ImageOff className="size-5" /></span>}
              <span className="min-w-0 flex-1">
                <span className="block font-medium khmer-safe">{pick(i, "title")}</span>
                <span className="line-clamp-2 block text-xs text-muted-foreground khmer-safe">{pick(i, "description")}</span>
                <span className="mt-1 flex items-center gap-2 text-sm font-semibold tabular-nums">
                  {money(i.skus[0].price, list.data!.currency)}
                  {i.skus[0].left && <Badge tone="amber">{<>{tr("{n} left", { n: i.skus[0].left })}</>}</Badge>}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      {list.data && items.length === 0 && <Empty>{tr("Nothing here right now")}</Empty>}

      {count > 0 && !open && (
        <div className="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-card/95 p-4 backdrop-blur">
          <Button size="lg" className="mx-auto flex w-full max-w-3xl" onClick={() => { setError(""); setOpen(true); }}>
            <ShoppingBasket className="size-5" /> {tr("View basket")} · {money(cart!.total, cart!.currency)}
          </Button>
        </div>
      )}

      {item && <ItemModal item={item} currency={outlet.currency} onClose={() => setItem(null)} onAdd={(s, n, o) => putLine("new", s, n, o)} />}
      {mine && <MyOrders onClose={() => setMine(false)} />}

      {open && view && (
        <Modal open onClose={() => { setOpen(false); setQuote(null); }} title={quote ? "Confirm your order" : "Your basket"} maxWidth="max-w-md">
          <div className="space-y-4">
            {view.lines.length === 0 && <Empty>{tr("Your basket is empty")}</Empty>}
            <ul className="divide-y divide-border">
              {view.lines.map((x) => (
                <li key={x.key} className="flex items-start justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium khmer-safe">{pick(x, "title") || x.sku}</p>
                    {detail(x) && <p className="text-xs text-muted-foreground khmer-safe">{detail(x)}</p>}
                    {x.problem ? <Badge tone="rose" className="mt-1">{PROBLEMS[x.problem] ?? "Not available now"}</Badge> : <p className="mt-0.5 text-sm tabular-nums">{money(x.gross, view.currency)}</p>}
                  </div>
                  {quote ? <span className="text-sm">× {x.qty}</span> : (
                    <div className="flex items-center gap-1">
                      {!x.problem && <Stepper value={Number(x.qty)} min={1} onChange={(n) => run(() => putLine(x.key, x.sku_id, n, x.options.map((o) => o.ref)))} />}
                      <button type="button" aria-label={tr("Remove")} disabled={busy} onClick={() => run(() => putLine(x.key, x.sku_id, 0, []))} className="grid size-9 cursor-pointer place-items-center text-muted-foreground hover:text-danger"><Trash2 className="size-4" /></button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
            <div className="space-y-1 border-t border-border pt-3 text-sm">
              {Number(view.tax) > 0 && <p className="flex justify-between text-muted-foreground"><span>{tr("Tax")}</span><span>{money(view.tax, view.currency)}</span></p>}
              <p className="flex justify-between text-lg font-semibold"><span>{tr("Total")}</span><span className="tabular-nums">{money(quote?.due ?? view.total, view.currency)}</span></p>
            </div>

            {!quote && view.lines.length > 0 && modes.length > 0 && (
              <div className="flex gap-2">
                {modes.map((m) => <Button key={m} type="button" variant={chosenMode === m ? "primary" : "outline"} className="h-11 flex-1" onClick={() => setMode(m)}>{tr(MODES[m] ?? m)}{m === "TABLE" && ` ${visit?.table?.label}`}</Button>)}
              </div>
            )}
            {!quote && modes.length === 0 && <p className="text-sm text-muted-foreground khmer-safe">{tr("Scan the code on your table to order here.")}</p>}

            {quote && (
              <>
                <Card className="bg-muted/30 p-3 text-sm khmer-safe">{tr(MODES[quote.mode] ?? quote.mode)}{quote.table && ` ${quote.table}`} · {pick(outlet, "name") || outlet.code}</Card>
                <div className="grid gap-2">
                  {quote.tenders.map((t) => <Button key={t} type="button" variant={chosenTender === t ? "primary" : "outline"} className="h-11" onClick={() => setTender(t)}>{tr(TENDERS[t] ?? t)}</Button>)}
                </div>
                {quote.mode === "PICKUP" && (
                  <div className="grid grid-cols-2 gap-2">
                    <Input placeholder={tr("Your name (optional)")} value={contact.name} maxLength={80} onChange={(e) => setContact({ ...contact, name: e.target.value })} />
                    <Input type="tel" placeholder={tr("Phone (optional)")} value={contact.phone} onChange={(e) => setContact({ ...contact, phone: e.target.value })} />
                  </div>
                )}
                <Input placeholder={tr("Note for the shop (optional)")} value={contact.note} maxLength={300} onChange={(e) => setContact({ ...contact, note: e.target.value })} />
              </>
            )}
            <ErrorNote>{error}</ErrorNote>
            {quote ? (
              <div className="flex gap-2">
                <Button variant="outline" size="lg" disabled={busy} onClick={() => setQuote(null)}>{tr("Back")}</Button>
                <Button size="lg" className="flex-1" disabled={busy || !online || !chosenTender} onClick={order}>{tr("Place order")} · {money(quote.due, quote.currency)}</Button>
              </div>
            ) : (
              <Button size="lg" className="w-full" disabled={busy || !online || !outlet.open || !chosenMode || view.lines.length === 0 || view.problems.length > 0} onClick={review}>{tr("Continue")}</Button>
            )}
          </div>
        </Modal>
      )}
    </PublicShell>
  );
}

export default function StorefrontPage() {
  return <Suspense><Storefront /></Suspense>;
}
