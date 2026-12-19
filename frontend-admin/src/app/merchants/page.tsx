"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, type FieldDef, FormModal, Status, useData, useRun } from "@/components/kso";
import { Button, Card, PageHeader, Section } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { json, pick, when } from "@/lib/kso";

interface Merchant { id: string; owner_id: string; legal_name: string; display_name_km: string; display_name_en: string; vertical: string; tax_id: string | null; contact_phone: string; state: string; version: number; decisions: { decision: string; reason: string; at: string }[] }
interface Review { id: string; title_km: string; title_en: string; category: string; description_en: string }
type Dialog = { kind: "edit"; m?: Merchant } | { kind: "decide"; m: Merchant; decision: string } | { kind: "shop"; m: Merchant } | { kind: "pharmacy"; p: Review; approve: boolean };

const VERTICALS = ["CAFE", "RESTAURANT", "MINIMART", "APPAREL", "PHARMACY"];
const CHOICES: Record<string, [string, string][]> = { SUBMITTED: [["APPROVE", "Approve"], ["REJECT", "Reject"]], APPROVED: [["SUSPEND", "Suspend"]], ACTIVE: [["SUSPEND", "Suspend"]], SUSPENDED: [["REINSTATE", "Reinstate"]] };

export default function MerchantsPage() {
  const { user, can, tr, ts, reloadBranches, refreshProfile } = useAuth();
  const reviewer = can("merchants", "approve");
  const { data, error, reload } = useData<Merchant[]>("/merchants");
  const pharmacy = useData<Review[]>(reviewer ? "/pharmacy-reviews" : null);
  const [d, setD] = useState<Dialog | null>(null);
  const act = useRun();
  const form = (m?: Merchant): FieldDef[] => [
    { name: "legal_name", label: "Registered name", value: m?.legal_name },
    { name: "display_name_km", label: "Shop name (Khmer)", value: m?.display_name_km, optional: true, half: true },
    { name: "display_name_en", label: "Shop name (English)", value: m?.display_name_en, optional: true, half: true },
    { name: "vertical", label: "Type of business", type: "select", value: m?.vertical ?? "CAFE", options: VERTICALS.map((v) => ({ value: v, label: ts(v) })), half: true },
    { name: "contact_phone", label: "Phone", type: "tel", value: m?.contact_phone, optional: true, half: true },
    { name: "tax_id", label: "Tax number", value: m?.tax_id ?? "", optional: true },
  ];
  return (
    <div className="space-y-5">
      <PageHeader title="Merchant Applications" subtitle={reviewer ? "Check new shops before they can sell" : "Apply once, then open your shop"}
        action={can("merchants", "create") && <Button onClick={() => setD({ kind: "edit" })}><Plus className="size-4" /> {tr("New application")}</Button>} />
      <ErrorNote>{error || act.error}</ErrorNote>
      {data?.length === 0 && <Card><Empty>{tr("No applications yet")}</Empty></Card>}
      <div className="grid gap-4 lg:grid-cols-2">
        {data?.map((m) => {
          const own = m.owner_id === user?.id;
          return (
            <Card key={m.id} className="p-5">
              <div className="flex items-start justify-between gap-3">
                <div><p className="font-semibold khmer-safe">{pick(m, "display_name") || m.legal_name}</p><p className="text-sm text-muted-foreground">{m.legal_name} · {ts(m.vertical)}</p><p className="text-sm text-muted-foreground">{m.contact_phone || "—"}{m.tax_id && ` · ${m.tax_id}`}</p></div>
                <Status value={m.state} />
              </div>
              {m.decisions.length > 0 && <ul className="mt-3 space-y-1 border-t border-border pt-3 text-xs text-muted-foreground khmer-safe">{m.decisions.map((x, i) => <li key={i}><b>{ts(x.decision)}</b> · {when(x.at)} · {x.reason}</li>)}</ul>}
              <div className="mt-4 flex flex-wrap gap-2">
                {own && ["DRAFT", "REJECTED"].includes(m.state) && <><Button size="sm" variant="outline" onClick={() => setD({ kind: "edit", m })}>{tr("Edit")}</Button><Button size="sm" disabled={act.busy} onClick={() => act.run(async () => { await apiFetch(`/merchants/${m.id}/submit`, json("POST")); await reload(); })}>{tr("Send for review")}</Button></>}
                {own && ["APPROVED", "ACTIVE"].includes(m.state) && <Button size="sm" onClick={() => setD({ kind: "shop", m })}>{tr("Open a shop")}</Button>}
                {reviewer && !own && CHOICES[m.state]?.map(([decision, label]) => <Button key={decision} size="sm" variant={["REJECT", "SUSPEND"].includes(decision) ? "danger" : "primary"} onClick={() => setD({ kind: "decide", m, decision })}>{tr(label)}</Button>)}
              </div>
            </Card>
          );
        })}
      </div>
      {reviewer && pharmacy.data && pharmacy.data.length > 0 && (
        <Section title="Pharmacy items to review" description="Only goods that may be sold without a prescription" flush>
          <ul className="divide-y divide-border px-5">
            {pharmacy.data.map((p) => (
              <li key={p.id} className="flex items-center justify-between gap-3 py-3 text-sm khmer-safe">
                <span><b className="font-medium">{pick(p, "title")}</b> · {p.category}<span className="block text-xs text-muted-foreground">{p.description_en}</span></span>
                <span className="flex gap-2"><Button size="sm" onClick={() => setD({ kind: "pharmacy", p, approve: true })}>{tr("Approve")}</Button><Button size="sm" variant="danger" onClick={() => setD({ kind: "pharmacy", p, approve: false })}>{tr("Reject")}</Button></span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {d?.kind === "edit" && <FormModal title={d.m ? "Edit application" : "New application"} intro="You can save now and finish later." fields={form(d.m)} onClose={() => setD(null)} onSubmit={async (v) => {
        const body = { ...v, tax_id: v.tax_id || null };
        await (d.m ? apiFetch(`/merchants/${d.m.id}`, json("PATCH", { ...body, version: d.m.version })) : apiFetch("/merchants", json("POST", body)));
        await reload();
      }} />}
      {d?.kind === "decide" && <FormModal title={ts(d.decision)} intro={d.m.legal_name} danger={["REJECT", "SUSPEND"].includes(d.decision)} submit="Confirm" fields={[{ name: "reason", label: "Reason", type: "textarea", hint: "The owner reads this, and it is kept for good." }]} onClose={() => setD(null)}
        onSubmit={async (v) => { await apiFetch(`/merchants/${d.m.id}/decision`, json("POST", { version: d.m.version, decision: d.decision, reason: v.reason })); await reload(); }} />}
      {d?.kind === "pharmacy" && <FormModal title={d.approve ? "Approve" : "Reject"} intro={pick(d.p, "title")} danger={!d.approve} submit="Confirm" fields={[{ name: "reason", label: "Reason", type: "textarea" }]} onClose={() => setD(null)}
        onSubmit={async (v) => { await apiFetch(`/products/${d.p.id}/pharmacy-review`, json("POST", { approve: d.approve, reason: v.reason })); await pharmacy.reload(); }} />}
      {d?.kind === "shop" && <FormModal title="Open a shop" submit="Create" fields={[
        { name: "slug", label: "Shop address", hint: "Small letters, numbers and dashes, e.g. chan-cafe" },
        { name: "name_km", label: "Shop name (Khmer)", value: d.m.display_name_km, half: true }, { name: "name_en", label: "Shop name (English)", value: d.m.display_name_en, half: true },
      ]} onClose={() => setD(null)} onSubmit={async (v) => { await apiFetch("/shops", json("POST", { ...v, merchant_id: d.m.id })); await refreshProfile(); await reloadBranches(); window.location.href = "/shops"; }} />}
    </div>
  );
}
