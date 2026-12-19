"use client";

import React, { Suspense, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ImagePlus, Plus, Search, Trash2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, type FieldDef, FormModal, NoBranch, Status, useBranch, useData, useRun } from "@/components/kso";
import { Button, Card, Input, Modal, PageHeader, PaginationBar, Select } from "@/components/ui";
import { apiFetch, apiFetchPage } from "@/lib/api";
import { type ModifierGroup, detail, json, money, photo, pick, when } from "@/lib/kso";

interface Sku { id: string; code: string; barcode: string | null; attributes: Record<string, string>; unit: string; tracking: string; sellable: boolean; active: boolean; version: number; price: string | null; tax_code: string | null; available: string | null; suspended: boolean; hide_low: boolean }
interface Product { id: string; title_km: string; title_en: string; description_km: string; description_en: string; category: string; synonyms: string[]; image_ref: string | null; visibility: string; available_from: string | null; available_to: string | null; pharmacy_review: string; version: number; modifiers: ModifierGroup[]; skus: Sku[] }
type Dialog = { title: string; intro?: string; submit?: string; fields: FieldDef[]; go: (v: Record<string, string>) => Promise<unknown>; children?: React.ReactNode };

const UNITS = ["EA", "CUP", "BOX", "PACK", "CASE", "BOTTLE", "G", "ML", "KG", "L"];
const opts = (xs: string[], f = (x: string) => x) => xs.map((value) => ({ value, label: f(value) }));
/** "size=M, color=Black" <-> { size: "M", color: "Black" } */
const readPairs = (s: string) => Object.fromEntries(s.split(",").map((x) => x.split("=").map((y) => y.trim())).filter((x) => x.length === 2 && x[0] && x[1]));
const writePairs = (o: Record<string, string>) => Object.entries(o).map(([k, v]) => `${k}=${v}`).join(", ");

function OptionsEditor({ p, currency, onSaved, onClose }: { p: Product; currency: string; onSaved: () => Promise<void>; onClose: () => void }) {
  const { tr } = useAuth();
  const [groups, setGroups] = useState<ModifierGroup[]>(() => structuredClone(p.modifiers));
  const { busy, error, run } = useRun();
  const edit = (fn: (g: ModifierGroup[]) => void) => setGroups((v) => { const c = structuredClone(v); fn(c); return c; });
  const priceOf = (x: ModifierGroup["choices"][0]) => (typeof x.price === "string" ? x.price : x.price?.[currency] ?? "");
  return (
    <Modal open onClose={onClose} title="Options" maxWidth="max-w-3xl">
      <div className="space-y-4">
        <p className="text-sm text-muted-foreground khmer-safe">{tr("For example size, sugar or extra shot. Set at least 1 to make a choice required.")}</p>
        {groups.map((g, i) => (
          <Card key={i} className="space-y-3 p-4">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-[1fr_1fr_1fr_80px_80px_40px]">
              <Input placeholder={tr("Code")} value={g.group_code} onChange={(e) => edit((v) => { v[i].group_code = e.target.value; })} />
              <Input placeholder={tr("Name (Khmer)")} value={g.name_km} onChange={(e) => edit((v) => { v[i].name_km = e.target.value; })} />
              <Input placeholder={tr("Name (English)")} value={g.name_en} onChange={(e) => edit((v) => { v[i].name_en = e.target.value; })} />
              <Input type="number" min={0} aria-label={tr("At least")} title={tr("At least")} value={g.min_count} onChange={(e) => edit((v) => { v[i].min_count = Number(e.target.value); })} />
              <Input type="number" min={1} aria-label={tr("At most")} title={tr("At most")} value={g.max_count} onChange={(e) => edit((v) => { v[i].max_count = Number(e.target.value); })} />
              <Button variant="ghost" aria-label={tr("Remove")} onClick={() => edit((v) => { v.splice(i, 1); })}><Trash2 className="size-4" /></Button>
            </div>
            {g.choices.map((c, j) => (
              <div key={j} className="grid grid-cols-2 gap-2 pl-4 sm:grid-cols-[1fr_1fr_1fr_110px_40px]">
                <Input placeholder={tr("Code")} value={c.code} onChange={(e) => edit((v) => { v[i].choices[j].code = e.target.value; })} />
                <Input placeholder={tr("Name (Khmer)")} value={c.name_km} onChange={(e) => edit((v) => { v[i].choices[j].name_km = e.target.value; })} />
                <Input placeholder={tr("Name (English)")} value={c.name_en} onChange={(e) => edit((v) => { v[i].choices[j].name_en = e.target.value; })} />
                <Input inputMode="decimal" placeholder={tr("Extra price")} value={priceOf(c)} onChange={(e) => edit((v) => { const x = v[i].choices[j]; x.price = { ...(typeof x.price === "object" ? x.price : {}), [currency]: e.target.value }; })} />
                <Button variant="ghost" aria-label={tr("Remove")} onClick={() => edit((v) => { v[i].choices.splice(j, 1); })}><Trash2 className="size-4" /></Button>
              </div>
            ))}
            <Button size="sm" variant="outline" className="ml-4" onClick={() => edit((v) => { v[i].choices.push({ code: "", name_km: "", name_en: "", price: {}, active: true }); })}><Plus className="size-3.5" /> {tr("Choice")}</Button>
          </Card>
        ))}
        <Button variant="outline" onClick={() => edit((v) => { v.push({ group_code: "", name_km: "", name_en: "", min_count: 0, max_count: 1, choices: [{ code: "", name_km: "", name_en: "", price: {}, active: true }] }); })}><Plus className="size-4" /> {tr("Option group")}</Button>
        <ErrorNote>{error}</ErrorNote>
        <div className="flex justify-end"><Button disabled={busy} onClick={async () => {
          const body = groups.map((g) => ({ ...g, choices: g.choices.map((c) => ({ ...c, active: c.active !== false, price: Object.fromEntries(Object.entries(typeof c.price === "object" ? c.price : {}).filter(([, v]) => v !== "")) })) }));
          if (await run(async () => { await apiFetch(`/products/${p.id}/modifiers`, json("PUT", body)); await onSaved(); })) onClose();
        }}>{tr("Save")}</Button></div>
      </div>
    </Modal>
  );
}

function RecipeEditor({ sku, branchId, onClose }: { sku: Sku; branchId: string; onClose: () => void }) {
  const { tr } = useAuth();
  const all = useData<Product[]>(`/products?outlet_id=${branchId}&page_size=100`);
  const now = useData<{ component_sku_id: string; factor: string; option_ref: string | null }[]>(`/skus/${sku.id}/components`);
  const [rows, setRows] = useState<{ component_sku_id: string; factor: string; option_ref: string }[]>([]);
  const { busy, error, run } = useRun();
  useEffect(() => { if (now.data) setRows(now.data.map((x) => ({ ...x, option_ref: x.option_ref ?? "" }))); }, [now.data]);
  const set = (i: number, x: Partial<(typeof rows)[0]>) => setRows((v) => v.map((r, j) => (j === i ? { ...r, ...x } : r)));
  const skus = (all.data ?? []).flatMap((p) => p.skus.filter((s) => s.id !== sku.id && s.active).map((s) => ({ id: s.id, label: `${s.code} · ${pick(p, "title")} (${s.unit})` })));
  return (
    <Modal open onClose={onClose} title={`${tr("Recipe or pack")} ${sku.code}`} maxWidth="max-w-3xl">
      <div className="space-y-3">
        <p className="text-sm text-muted-foreground khmer-safe">{tr("What one unit uses up. Orders already placed keep the old recipe.")}</p>
        <ErrorNote>{all.error || now.error || error}</ErrorNote>
        {rows.map((r, i) => (
          <div key={i} className="grid grid-cols-[1fr_100px_140px_40px] gap-2">
            <Select searchable aria-label={tr("Component")} value={r.component_sku_id} onChange={(e) => set(i, { component_sku_id: e.target.value })}><option value="">—</option>{skus.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}</Select>
            <Input inputMode="decimal" placeholder={tr("Quantity")} value={r.factor} onChange={(e) => set(i, { factor: e.target.value })} />
            <Input placeholder={tr("Only for option")} title="size:L" value={r.option_ref} onChange={(e) => set(i, { option_ref: e.target.value })} />
            <Button variant="ghost" aria-label={tr("Remove")} onClick={() => setRows((v) => v.filter((_, j) => j !== i))}><Trash2 className="size-4" /></Button>
          </div>
        ))}
        <div className="flex justify-between"><Button variant="outline" onClick={() => setRows((v) => [...v, { component_sku_id: "", factor: "1", option_ref: "" }])}><Plus className="size-4" /> {tr("Component")}</Button>
          <Button disabled={busy || rows.length === 0 || rows.some((r) => !r.component_sku_id)} onClick={async () => (await run(() => apiFetch(`/skus/${sku.id}/components`, json("PUT", rows.map((r) => ({ ...r, option_ref: r.option_ref || null })))))) && onClose()}>{tr("Save")}</Button></div>
      </div>
    </Modal>
  );
}

function Catalog() {
  const { can, tr, ts } = useAuth();
  const b = useBranch();
  const params = useSearchParams();
  const router = useRouter();
  const [typed, setTyped] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(25);
  const [data, setData] = useState<{ data: Product[]; meta: { total: number } } | null>(null);
  const [loadError, setLoadError] = useState("");
  const taxes = useData<{ code: string; name_en: string; name_km: string }[]>("/tax-codes");
  const [d, setD] = useState<Dialog | null>(null);
  const [editor, setEditor] = useState<{ kind: "options"; p: Product } | { kind: "recipe"; s: Sku } | null>(null);
  const [target, setTarget] = useState<Product | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const act = useRun();
  const edit = can("catalog", "update");
  const id = b?.id;

  useEffect(() => { const t = setTimeout(() => { setQ(typed.trim()); setPage(1); }, 300); return () => clearTimeout(t); }, [typed]);
  const load = React.useCallback(async () => {
    if (!id) return;
    try {
      setData(await apiFetchPage<Product>(`/products?outlet_id=${id}&page=${page}&page_size=${size}${q ? `&q=${encodeURIComponent(q)}` : ""}`));
      setLoadError("");
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e));
    }
  }, [id, page, size, q]);
  useEffect(() => void load(), [load]);

  const send = async (path: string, method: string, body: unknown) => { const r = await apiFetch<{ id: string }>(path, json(method, body)); await load(); return r; };
  const skuFields = (s?: Sku): FieldDef[] => [
    ...(s ? [] : [{ name: "code", label: "SKU code", half: true, hint: "Cannot be changed later" } as FieldDef]),
    { name: "barcode", label: "Barcode", value: s?.barcode ?? "", optional: true, half: true },
    { name: "attributes", label: "Variant", value: s ? writePairs(s.attributes) : "", optional: true, hint: "e.g. size=M, color=Black" },
    { name: "unit", label: "Unit", type: "select", value: s?.unit ?? "EA", options: opts(UNITS, ts), half: true },
    ...(s ? [{ name: "active", label: "In use", type: "checkbox", value: s.active ? "1" : "" } as FieldDef] : [{ name: "tracking", label: "Stock", type: "select", half: true, options: [{ value: "STOCK", label: tr("Count each unit") }, { value: "RECIPE", label: tr("Made from ingredients or a pack") }, { value: "NONE", label: tr("Not counted") }] } as FieldDef]),
    { name: "sellable", label: "Sold to customers", type: "checkbox", value: s ? (s.sellable ? "1" : "") : "1" },
  ];
  const productFields = (p?: Product): FieldDef[] => [
    { name: "title_km", label: "Name (Khmer)", value: p?.title_km, half: true }, { name: "title_en", label: "Name (English)", value: p?.title_en, half: true },
    { name: "category", label: "Category", value: p?.category, half: true }, { name: "visibility", label: "Visibility", type: "select", value: p?.visibility ?? "VISIBLE", options: opts(p ? ["DRAFT", "VISIBLE", "HIDDEN", "RETIRED"] : ["DRAFT", "VISIBLE", "HIDDEN"], ts), half: true },
    { name: "description_km", label: "Description (Khmer)", type: "textarea", value: p?.description_km, optional: true }, { name: "description_en", label: "Description (English)", type: "textarea", value: p?.description_en, optional: true },
    { name: "synonyms", label: "Other search words", value: p?.synonyms.join(", "), optional: true },
    { name: "available_from", label: "Sold from", type: "time", value: p?.available_from ?? "", optional: true, half: true }, { name: "available_to", label: "Sold until", type: "time", value: p?.available_to ?? "", optional: true, half: true },
  ];
  const productBody = (v: Record<string, string>) => ({ title_km: v.title_km, title_en: v.title_en, category: v.category, visibility: v.visibility, description_km: v.description_km, description_en: v.description_en, synonyms: v.synonyms.split(",").map((x) => x.trim()).filter(Boolean), available_from: v.available_from || null, available_to: v.available_to || null });
  const newProduct = () => b && setD({ title: "New Product", submit: "Create", intro: "Set the price after saving.", fields: [...productFields(), ...skuFields()], go: (v) => send("/products", "POST", { shop_id: b.shop_id, ...productBody(v), skus: [{ code: v.code, barcode: v.barcode || null, attributes: readPairs(v.attributes), unit: v.unit, tracking: v.tracking, sellable: v.sellable === "1" }] }) });
  const wantsNew = params.get("create") === "1";
  useEffect(() => {
    if (!wantsNew || !b) return;
    newProduct();
    router.replace("/catalog");
    // Open once when the quick-create link is used.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wantsNew, b?.id]);

  if (!b) return <NoBranch />;
  const price = (s: Sku) => act.run(async () => {
    const past = await apiFetch<{ id: string; amount: string; currency: string; starts_at: string; ends_at: string | null }[]>(`/skus/${s.id}/prices?outlet_id=${b.id}`);
    setD({
      title: "Price", intro: `${s.code} · ${b.code}`,
      fields: [{ name: "amount", label: `${tr("Price")} (${b.currency})`, type: "number", value: s.price ?? "" }, { name: "tax_code", label: "Tax", type: "select", value: s.tax_code ?? "ZERO", options: (taxes.data ?? []).map((t) => ({ value: t.code, label: pick(t, "name") || t.code })) }, { name: "starts_at", label: "Starts on", type: "datetime-local", optional: true, hint: "Empty means now" }],
      children: past.length > 0 && <ul className="max-h-32 space-y-1 overflow-y-auto rounded-lg bg-muted/50 p-3 text-xs">{past.map((x) => <li key={x.id} className="flex justify-between"><span>{when(x.starts_at)} – {x.ends_at ? when(x.ends_at) : tr("now")}</span><b>{money(x.amount, x.currency)}</b></li>)}</ul>,
      go: (v) => send("/prices", "POST", { outlet_id: b.id, sku_id: s.id, currency: b.currency, amount: v.amount, tax_code: v.tax_code, starts_at: v.starts_at ? new Date(v.starts_at).toISOString() : null, replace_current: past.some((x) => !x.ends_at) }),
    });
  });
  const total = data?.meta.total ?? 0;

  return (
    <div className="space-y-5">
      <PageHeader title="Catalog" subtitle={`${tr("Prices and stock of")} ${pick(b, "name") || b.code}`} action={can("catalog", "create") && <Button onClick={newProduct}><Plus className="size-4" /> {tr("New Product")}</Button>} />
      <div className="relative max-w-sm"><Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" /><Input className="pl-9" placeholder={tr("Name, code or barcode")} value={typed} onChange={(e) => setTyped(e.target.value)} /></div>
      <ErrorNote>{loadError || act.error}</ErrorNote>
      <input ref={file} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => {
        const f = e.target.files?.[0];
        e.target.value = "";
        if (!f || !target) return;
        const body = new FormData();
        body.append("file", f);
        void act.run(async () => { await apiFetch(`/products/${target.id}/image`, { method: "POST", body }); await load(); });
      }} />
      {data?.data.length === 0 && <Card><Empty>{tr("No products yet")}</Empty></Card>}
      <div className="space-y-3">
        {data?.data.map((p) => (
          <Card key={p.id} className="p-4">
            <div className="flex flex-wrap items-start gap-4">
              <button type="button" disabled={!edit || act.busy} aria-label={tr("Change photo")} onClick={() => { setTarget(p); file.current?.click(); }} className="grid size-16 shrink-0 cursor-pointer place-items-center overflow-hidden rounded-lg bg-muted text-muted-foreground disabled:cursor-default">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {p.image_ref ? <img src={photo(p.image_ref)} alt="" className="size-full object-cover" /> : <ImagePlus className="size-5" />}
              </button>
              <div className="min-w-0 flex-1">
                <p className="font-semibold khmer-safe">{p.title_km}</p><p className="text-sm text-muted-foreground">{p.title_en} · {tr(p.category)}</p>
                <div className="mt-1 flex flex-wrap gap-1.5"><Status value={p.visibility} />{p.pharmacy_review !== "NONE" && <Status value={p.pharmacy_review} />}{p.available_from && <span className="text-xs text-muted-foreground">{p.available_from}–{p.available_to}</span>}</div>
              </div>
              {edit && (
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" onClick={() => setD({ title: "Edit product", fields: productFields(p), go: (v) => send(`/products/${p.id}`, "PATCH", { version: p.version, ...productBody(v) }) })}>{tr("Edit")}</Button>
                  <Button size="sm" variant="outline" onClick={() => setEditor({ kind: "options", p })}>{tr("Options")} ({p.modifiers.length})</Button>
                  <Button size="sm" variant="outline" onClick={() => setD({ title: "Add variant", submit: "Create", fields: skuFields(), go: (v) => send(`/products/${p.id}/skus`, "POST", { code: v.code, barcode: v.barcode || null, attributes: readPairs(v.attributes), unit: v.unit, tracking: v.tracking, sellable: v.sellable === "1" }) })}><Plus className="size-3.5" /> {tr("Variant")}</Button>
                </div>
              )}
            </div>
            <ul className="mt-3 divide-y divide-border border-t border-border">
              {p.skus.map((s) => (
                <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                  <span className="min-w-40"><b className="font-medium">{s.code}</b>{detail(s) && <span className="khmer-safe"> · {detail(s)}</span>}{!s.active && <span className="text-danger"> · {tr("Not in use")}</span>}{!s.sellable && <span className="text-muted-foreground khmer-safe"> · {tr("Ingredient")}</span>}</span>
                  <span className="font-semibold tabular-nums">{money(s.price, b.currency)}</span>
                  <span className="text-muted-foreground khmer-safe">{s.available === null ? tr("Not counted") : `${s.available} ${ts(s.unit)}`}</span>
                  {edit && (
                    <span className="flex flex-wrap gap-1.5">
                      <Button size="sm" variant="outline" disabled={act.busy} onClick={() => price(s)}>{tr("Price")}</Button>
                      {s.tracking === "RECIPE" && <Button size="sm" variant="outline" onClick={() => setEditor({ kind: "recipe", s })}>{tr("Recipe")}</Button>}
                      <Button size="sm" variant="ghost" onClick={() => setD({ title: s.code, fields: skuFields(s), go: (v) => send(`/skus/${s.id}`, "PATCH", { version: s.version, barcode: v.barcode || null, attributes: readPairs(v.attributes), unit: v.unit, sellable: v.sellable === "1", active: v.active === "1" }) })}>{tr("Edit")}</Button>
                      {s.sellable && <Button size="sm" variant={s.suspended ? "primary" : "ghost"} disabled={act.busy} onClick={() => act.run(() => send(`/outlets/${b.id}/listings/${s.id}`, "PUT", { suspended: !s.suspended }))}>{tr(s.suspended ? "Sell again" : "Stop selling here")}</Button>}
                      {s.sellable && <label className="flex items-center gap-1.5 text-xs khmer-safe"><input type="checkbox" checked={s.hide_low} disabled={act.busy} onChange={(e) => act.run(() => send(`/outlets/${b.id}/listings/${s.id}`, "PUT", { hide_low: e.target.checked }))} />{tr("Hide when low")}</label>}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </Card>
        ))}
      </div>
      {total > 0 && <PaginationBar page={page} totalPages={Math.max(1, Math.ceil(total / size))} totalItems={total} pageSize={size} onPageChange={setPage} onPageSizeChange={(n) => { setSize(n); setPage(1); }} />}
      {d && <FormModal title={d.title} intro={d.intro} submit={d.submit} fields={d.fields} onSubmit={d.go} onClose={() => setD(null)}>{d.children}</FormModal>}
      {editor?.kind === "options" && <OptionsEditor p={editor.p} currency={b.currency} onSaved={load} onClose={() => setEditor(null)} />}
      {editor?.kind === "recipe" && <RecipeEditor sku={editor.s} branchId={b.id} onClose={() => setEditor(null)} />}
    </div>
  );
}

export default function CatalogPage() {
  return <Suspense><Catalog /></Suspense>;
}
