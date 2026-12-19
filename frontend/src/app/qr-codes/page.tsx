"use client";

import { useState } from "react";
import { Printer, RefreshCw } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, FormModal, NoBranch, useBranch, useData, useRun } from "@/components/kso";
import { Button, Card, Modal, PageHeader } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { json, pick, qrImage } from "@/lib/kso";

interface Qr { id: string; kind: string; table_id: string | null; table: string | null; revision: number; url: string }

export default function QrPage() {
  const { can, tr } = useAuth();
  const b = useBranch();
  const { data, error, reload } = useData<Qr[]>(b ? `/outlets/${b.id}/qr-links` : null);
  const setup = useData<{ tables: { id: string; label: string }[] }>(b ? `/outlets/${b.id}/setup` : null);
  const [rotate, setRotate] = useState<Qr | null>(null);
  const [print, setPrint] = useState(false);
  const act = useRun();
  if (!b) return <NoBranch />;
  const missing = (setup.data?.tables ?? []).filter((t) => !data?.some((q) => q.table_id === t.id));
  const noShop = data && !data.some((q) => q.kind === "SHOP");
  const create = () => act.run(async () => {
    if (noShop) await apiFetch(`/outlets/${b.id}/qr-links`, json("POST", { kind: "SHOP" }));
    for (const t of missing) await apiFetch(`/outlets/${b.id}/qr-links`, json("POST", { kind: "TABLE", table_id: t.id }));
    await reload();
  });
  const label = (q: Qr) => (q.table ? `${tr("Table")} ${q.table}` : tr("Shop front"));
  return (
    <div className="space-y-5">
      <PageHeader title="QR Codes" subtitle="One code for the shop front and one for each table. These codes open the menu, they never take money." action={<>
        {can("qr_codes", "create") && (missing.length > 0 || noShop) && <Button disabled={act.busy} onClick={create}>{tr("Create missing codes")} ({missing.length + (noShop ? 1 : 0)})</Button>}
        {data && data.length > 0 && <Button variant="outline" onClick={() => setPrint(true)}><Printer className="size-4" /> {tr("Print sheet")}</Button>}
      </>} />
      <ErrorNote>{error || act.error}</ErrorNote>
      {data?.length === 0 && <Card><Empty>{tr("No codes yet")}</Empty></Card>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {data?.map((q) => (
          <Card key={q.id} className="p-4 text-center">
            <p className="font-semibold khmer-safe">{label(q)}</p>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={qrImage(q.url)} alt={label(q)} className="mx-auto my-3 size-44 rounded-lg bg-white p-2" />
            <a href={q.url} target="_blank" rel="noreferrer" className="block truncate text-xs text-primary hover:underline">{q.url}</a>
            <p className="mt-1 text-xs text-muted-foreground">{tr("Version")} {q.revision}</p>
            {can("qr_codes", "update") && <Button size="sm" variant="outline" className="mt-3" onClick={() => setRotate(q)}><RefreshCw className="size-3.5" /> {tr("Replace")}</Button>}
          </Card>
        ))}
      </div>
      {rotate && <FormModal title="Replace code" intro="The printed code stops working at once. Print the new one and change the sticker. Open orders are not affected." submit="Replace" danger fields={[{ name: "reason", label: "Reason" }]} onClose={() => setRotate(null)} onSubmit={async (v) => { await apiFetch(`/qr-links/${rotate.id}/rotate`, json("POST", v)); await reload(); }} />}
      {print && (
        <Modal open onClose={() => setPrint(false)} title="Print sheet" maxWidth="max-w-3xl">
          <Button className="no-print mb-4" onClick={() => window.print()}><Printer className="size-4" /> {tr("Print")}</Button>
          <div className="print-area grid grid-cols-3 gap-4 bg-white p-2 text-black">
            {data?.map((q) => (
              <div key={q.id} className="break-inside-avoid rounded-lg border border-neutral-300 p-3 text-center">
                <p className="text-sm">{pick(b, "name") || b.code}</p>
                <p className="text-lg font-bold">{q.table ? `តុ ${q.table}` : "ម៉ឺនុយ / Menu"}</p>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={qrImage(q.url)} alt="" className="mx-auto w-full" />
                <p className="text-xs">ស្កេនដើម្បីមើលម៉ឺនុយ និងបញ្ជាទិញ<br />Scan to see the menu and order</p>
              </div>
            ))}
          </div>
        </Modal>
      )}
    </div>
  );
}
