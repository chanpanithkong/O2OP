"use client";

import { useEffect, useRef, useState } from "react";
import { Plus, Upload } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, NoBranch, Status, useBranch, useData, useRun } from "@/components/kso";
import { Badge, Button, Card, Input, PageHeader, Section, cn } from "@/components/ui";
import { apiFetch, getAccessToken, getApiBase } from "@/lib/api";
import { json, when } from "@/lib/kso";

interface Row { sku: string; title_km: string; title_en: string; category: string; unit: string; price: string; skip: boolean; issues: string[] }
interface Import { id: string; operation_key: string; status: string; version: number; pages: { page: number; checksum: string }[]; rows: Row[]; needs_review: number; result: { created: string[] } | null; created_at: string }
const ISSUES: Record<string, string> = { PRICE: "Check the price", TITLE: "Name missing", SKU: "Check the code", DUPLICATE_ROW: "Code used twice", EXISTS: "Already in the catalog", UNIT: "Unknown unit" };

/** Menu pages are private, so the picture is fetched with the sign-in token instead of a plain address. */
function PageImage({ path }: { path: string }) {
  const [src, setSrc] = useState("");
  useEffect(() => {
    let url = "";
    let live = true;
    fetch(`${getApiBase()}${path}`, { headers: { Authorization: `Bearer ${getAccessToken()}` } }).then((r) => (r.ok ? r.blob() : null)).then((b) => {
      if (!b || !live) return;
      url = URL.createObjectURL(b);
      setSrc(url);
    });
    return () => { live = false; URL.revokeObjectURL(url); };
  }, [path]);
  // eslint-disable-next-line @next/next/no-img-element
  return src ? <a href={src} target="_blank" rel="noreferrer"><img src={src} alt="" className="max-h-[480px] w-full rounded-lg border border-border object-contain" /></a> : null;
}

export default function ImportsPage() {
  const { tr } = useAuth();
  const b = useBranch();
  const { data, error, reload } = useData<Import[]>(b ? `/catalog/imports?outlet_id=${b.id}` : null);
  const [cur, setCur] = useState<Import | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [text, setText] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const act = useRun();
  if (!b) return <NoBranch />;
  const open = (i: Import | null) => { setCur(i); setRows(i?.rows ?? []); setText(""); act.setError(""); };
  const upload = async (key: string, page: number, f?: File) => {
    const body = new FormData();
    body.append("outlet_id", b.id);
    body.append("operation_key", key);
    body.append("page", String(page));
    if (f) body.append("file", f);
    return apiFetch<Import>("/catalog/imports", { method: "POST", body });
  };
  const locked = cur?.status === "APPROVED" || Boolean(cur?.result?.created);
  const set = (i: number, x: Partial<Row>) => setRows((v) => v.map((r, j) => (j === i ? { ...r, ...x } : r)));
  const save = async (i: Import) => apiFetch<Import>(`/catalog/imports/${i.id}/rows`, json("PUT", { version: i.version, rows: rows.map(({ issues: _, ...r }) => r) }));
  return (
    <div className="space-y-5">
      <PageHeader title="Menu Import" subtitle="Upload photos of a paper menu for reference, type or paste the items, check them, then publish" action={<Button disabled={act.busy} onClick={() => act.run(async () => { open(await upload(crypto.randomUUID(), 1)); await reload(); })}><Plus className="size-4" /> {tr("New import")}</Button>} />
      <ErrorNote>{error || act.error}</ErrorNote>
      {!cur ? (
        <Card>
          {data?.length === 0 && <Empty>{tr("No imports yet")}</Empty>}
          <ul className="divide-y divide-border">{data?.map((i) => <li key={i.id}><button type="button" onClick={() => open(i)} className="flex w-full cursor-pointer items-center justify-between gap-3 px-5 py-3 text-left text-sm hover:bg-muted/40 khmer-safe"><span>{when(i.created_at)} · {i.pages.length} {tr("pages")} · {i.rows.length} {tr("items")}</span><Status value={i.status} /></button></li>)}</ul>
        </Card>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center gap-3"><Button variant="outline" size="sm" onClick={() => { open(null); void reload(); }}>{tr("Back")}</Button><Status value={cur.status} /></div>
          {!locked && (
            <div className="grid gap-4 lg:grid-cols-2">
              <Section title="1. Menu photos" actions={<Button size="sm" variant="outline" disabled={act.busy} onClick={() => file.current?.click()}><Upload className="size-4" /> {tr("Add photo")}</Button>}>
                <input ref={file} type="file" multiple accept="image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => {
                  const files = [...(e.target.files ?? [])];
                  e.target.value = "";
                  void act.run(async () => { let i = cur; for (const f of files) { i = await upload(i.operation_key, Math.max(0, ...i.pages.map((p) => p.page)) + 1, f); setCur(i); } });
                }} />
                <div className="space-y-3">{cur.pages.map((p) => <PageImage key={p.checksum} path={`/catalog/imports/${cur.id}/pages/${p.page}`} />)}{cur.pages.length === 0 && <p className="text-sm text-muted-foreground khmer-safe">{tr("No photos yet. They are only for you to read from; the text is typed below.")}</p>}</div>
              </Section>
              <Section title="2. Menu text" description="One item per line: code | Khmer name | English name | category | price">
                <textarea rows={8} value={text} onChange={(e) => setText(e.target.value)} placeholder={"C5 | តែបៃតង | Green tea | Drinks | 5000"} className="w-full rounded-lg border border-input bg-card p-3 font-mono text-sm khmer-safe" />
                <Button className="mt-2" disabled={act.busy || !text.trim()} onClick={() => act.run(async () => { const i = await apiFetch<Import>(`/catalog/imports/${cur.id}/parse`, json("POST", { version: cur.version, text })); open(i); })}>{tr("Read items")}</Button>
              </Section>
            </div>
          )}
          {rows.length > 0 && (
            <Section title={locked ? "Published items" : "3. Check the items"} flush actions={!locked && <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={act.busy} onClick={() => act.run(async () => open(await save(cur)))}>{tr("Save and check")}</Button>
              <Button size="sm" disabled={act.busy || rows.some((r) => !r.skip && r.issues.length > 0)} onClick={() => act.run(async () => { const i = await save(cur); if (i.needs_review) return open(i); await apiFetch(`/catalog/imports/${i.id}/approve`, json("POST", { version: i.version })); const list = await apiFetch<Import[]>(`/catalog/imports?outlet_id=${b.id}`); open(list.find((x) => x.id === i.id) ?? null); })}>{tr("Publish items")}</Button>
            </div>}>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[900px] text-sm">
                  <tbody className="divide-y divide-border">
                    {rows.map((r, i) => (
                      <tr key={i} className={cn(r.skip && "opacity-50", r.issues.length > 0 && "bg-danger-soft/40")}>
                        {(["sku", "title_km", "title_en", "category", "unit", "price"] as const).map((k) => <td key={k} className="p-1.5"><Input aria-label={k} disabled={locked} value={r[k]} onChange={(e) => set(i, { [k]: e.target.value })} /></td>)}
                        <td className="p-1.5"><div className="flex flex-wrap gap-1">{r.issues.map((x) => <Badge key={x} tone="rose">{ISSUES[x] ?? x}</Badge>)}</div></td>
                        <td className="p-1.5"><label className="flex items-center gap-1.5 text-xs whitespace-nowrap khmer-safe"><input type="checkbox" disabled={locked} checked={r.skip} onChange={(e) => set(i, { skip: e.target.checked })} />{tr("Skip")}</label></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Section>
          )}
        </div>
      )}
    </div>
  );
}
