"use client";

import React, { useState } from "react";
import { CheckCircle2, MapPin, Plus, Truck, XCircle } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, Button, Card, Input, Modal, PageHeader, Section, Select } from "@/components/ui";
import { apiFetch } from "@/lib/api";

interface Zone {
  id: string;
  outlet_id: string;
  code: string;
  name_en: string;
  name_km: string;
  khan: string;
  sangkat: string;
  strategy: string;
  fee: string;
  currency: string;
  revision: number;
  active: boolean;
}

interface Dispatch {
  id: string;
  order_id: string;
  provider: string;
  state: string;
  cod_due: string;
  cod_collected: string;
  currency: string;
  proof_ref: string | null;
}

export default function DeliveryPage() {
  const { tr, can, activeBranchId, branches } = useAuth();
  const q = activeBranchId ? `?outlet_id=${activeBranchId}` : "";
  const zones = useData<Zone[]>(`/delivery/zones${q}`, 30000);
  const dispatches = useData<Dispatch[]>(`/delivery/dispatches${q}`, 15000);

  const [lat, setLat] = useState("11.565");
  const [lng, setLng] = useState("104.925");
  const [quoteRes, setQuoteRes] = useState<string>("");
  const [msg, setMsg] = useState("");

  // Create Zone modal
  const [zoneOpen, setZoneOpen] = useState(false);
  const [zCode, setZCode] = useState("Z3");
  const [zNameEn, setZNameEn] = useState("Sen Sok");
  const [zNameKm, setZNameKm] = useState("សែនសុខ");
  const [zKhan, setZKhan] = useState("Sen Sok");
  const [zFee, setZFee] = useState("6000");
  const [zStrategy, setZStrategy] = useState("ZONE_FLAT");

  // Handoff modal
  const [handoffTarget, setHandoffTarget] = useState<Dispatch | null>(null);
  const [proofRef, setProofRef] = useState("photo://handoff-proof.jpg");
  const [codCollected, setCodCollected] = useState("0");

  const defaultOutletId = activeBranchId || branches[0]?.id || zones.data?.[0]?.outlet_id || "";

  const testQuote = async () => {
    if (!defaultOutletId) return;
    try {
      const res = await apiFetch<{ eligible: boolean; zone_code?: string; fee?: string; currency?: string; fallback_mode?: string }>("/delivery/quotes", {
        method: "POST",
        body: JSON.stringify({ outlet_id: defaultOutletId, mode: "DELIVERY", latitude: Number(lat), longitude: Number(lng), merchandise_subtotal: "18000" }),
      });
      setQuoteRes(
        res.eligible
          ? `${res.zone_code}: ${res.fee} ${res.currency}`
          : `${tr("Outside coverage")} (${res.fallback_mode || "PICKUP"})`
      );
    } catch (e) {
      setQuoteRes(e instanceof Error ? e.message : tr("Quote error"));
    }
  };

  const createZone = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!defaultOutletId) return;
    setMsg("");
    try {
      await apiFetch("/delivery/zones", {
        method: "POST",
        body: JSON.stringify({
          outlet_id: defaultOutletId,
          code: zCode,
          name_en: zNameEn,
          name_km: zNameKm,
          khan: zKhan,
          strategy: zStrategy,
          fee: zFee,
          currency: "KHR",
          polygon: [[11.58, 104.85], [11.58, 104.90], [11.62, 104.90], [11.62, 104.85]],
        }),
      });
      setZoneOpen(false);
      setMsg(tr("Delivery zone created"));
      await zones.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Action failed"));
    }
  };

  const completeHandoff = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!handoffTarget) return;
    setMsg("");
    try {
      await apiFetch(`/delivery/dispatches/${handoffTarget.id}/handoff`, {
        method: "POST",
        body: JSON.stringify({ proof_ref: proofRef, cod_collected: codCollected }),
      });
      setHandoffTarget(null);
      setMsg(tr("Delivery handoff recorded"));
      await dispatches.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Action failed"));
    }
  };

  const markFailed = async (d: Dispatch) => {
    setMsg("");
    try {
      await apiFetch(`/delivery/dispatches/${d.id}/fail`, {
        method: "POST",
        body: JSON.stringify({ reason: "Customer unreachable", return_to_outlet: true }),
      });
      setMsg(tr("Delivery marked failed and returned"));
      await dispatches.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Action failed"));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={tr("Delivery & Zones")}
        subtitle={tr("Coverage zones, server-side fee quotes, and rider dispatch tracking")}
        action={
          can("delivery", "create") && (
            <Button className="h-9" onClick={() => setZoneOpen(true)}>
              <Plus className="size-4" /> {tr("New Zone")}
            </Button>
          )
        }
      />
      <ErrorNote>{zones.error || dispatches.error}</ErrorNote>
      {msg && <Card className="p-3 text-sm">{msg}</Card>}

      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-xs font-medium text-muted-foreground">
            {tr("Latitude")}
            <Input value={lat} onChange={(e) => setLat(e.target.value)} className="mt-1 w-36" />
          </label>
          <label className="text-xs font-medium text-muted-foreground">
            {tr("Longitude")}
            <Input value={lng} onChange={(e) => setLng(e.target.value)} className="mt-1 w-36" />
          </label>
          <Button variant="secondary" className="h-9" onClick={testQuote}>
            <MapPin className="size-4" /> {tr("Estimate Delivery Fee")}
          </Button>
          {quoteRes && <Badge tone="info">{quoteRes}</Badge>}
        </div>
      </Card>

      <Section title={tr("Active Delivery Zones")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">{tr("Code")}</th>
                <th className="px-4 py-2.5">{tr("Zone Name")}</th>
                <th className="px-4 py-2.5">{tr("Khan / Sangkat")}</th>
                <th className="px-4 py-2.5">{tr("Strategy")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Fee")}</th>
                <th className="px-4 py-2.5">{tr("Rev")}</th>
                <th className="px-4 py-2.5">{tr("Status")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(zones.data ?? []).map((z) => (
                <tr key={z.id} className="hover:bg-muted/30">
                  <td className="px-4 py-2.5 font-mono font-semibold">{z.code}</td>
                  <td className="px-4 py-2.5 khmer-safe">{z.name_en} {z.name_km && <span className="text-muted-foreground">· {z.name_km}</span>}</td>
                  <td className="px-4 py-2.5 text-muted-foreground">{z.khan}{z.sangkat ? `, ${z.sangkat}` : ""}</td>
                  <td className="px-4 py-2.5"><Badge tone="neutral">{z.strategy}</Badge></td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{z.fee} {z.currency}</td>
                  <td className="px-4 py-2.5 font-mono">v{z.revision}</td>
                  <td className="px-4 py-2.5"><Badge tone={z.active ? "success" : "warning"}>{z.active ? "ACTIVE" : "PAUSED"}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
          {(zones.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>

      <Section title={tr("Delivery Dispatches")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">{tr("Order")}</th>
                <th className="px-4 py-2.5">{tr("Provider")}</th>
                <th className="px-4 py-2.5 text-right">{tr("COD Due")}</th>
                <th className="px-4 py-2.5 text-right">{tr("COD Collected")}</th>
                <th className="px-4 py-2.5">{tr("Proof")}</th>
                <th className="px-4 py-2.5">{tr("Status")}</th>
                <th className="px-4 py-2.5 text-right">{tr("Actions")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(dispatches.data ?? []).map((d) => (
                <tr key={d.id} className="hover:bg-muted/30">
                  <td className="px-4 py-2.5 font-mono text-xs">{d.order_id.slice(0, 8)}</td>
                  <td className="px-4 py-2.5 flex items-center gap-1.5"><Truck className="size-3.5 text-primary" /> {d.provider}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{d.cod_due} {d.currency}</td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums">{d.cod_collected} {d.currency}</td>
                  <td className="px-4 py-2.5 text-xs text-muted-foreground">{d.proof_ref || "—"}</td>
                  <td className="px-4 py-2.5"><Badge tone={d.state === "DELIVERED" ? "success" : d.state === "FAILED" ? "danger" : "info"}>{d.state}</Badge></td>
                  <td className="px-4 py-2.5 text-right">
                    {d.state !== "DELIVERED" && d.state !== "RETURNED" && can("delivery", "process") && (
                      <div className="inline-flex items-center gap-1.5">
                        <Button variant="secondary" className="h-7 text-xs" onClick={() => { setHandoffTarget(d); setCodCollected(d.cod_due); }}>
                          <CheckCircle2 className="size-3.5" /> {tr("Handoff")}
                        </Button>
                        <Button variant="ghost" className="h-7 text-xs text-danger" onClick={() => markFailed(d)}>
                          <XCircle className="size-3.5" /> {tr("Fail")}
                        </Button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {(dispatches.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>

      <Modal open={zoneOpen} onClose={() => setZoneOpen(false)} title={tr("New Delivery Zone")}>
        <form onSubmit={createZone} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Code")}
              <Input required value={zCode} onChange={(e) => setZCode(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Strategy")}
              <Select value={zStrategy} onChange={(e) => setZStrategy(e.target.value)}>
                <option value="ZONE_FLAT">{tr("Zone Flat Fee")}</option>
                <option value="DISTANCE">{tr("Distance Curve")}</option>
              </Select>
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Zone Name (EN)")}
              <Input required value={zNameEn} onChange={(e) => setZNameEn(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Zone Name (KM)")}
              <Input value={zNameKm} onChange={(e) => setZNameKm(e.target.value)} />
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Khan")}
              <Input value={zKhan} onChange={(e) => setZKhan(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Fee (KHR)")}
              <Input type="number" required value={zFee} onChange={(e) => setZFee(e.target.value)} />
            </label>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setZoneOpen(false)}>{tr("Cancel")}</Button>
            <Button type="submit">{tr("Save")}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!handoffTarget} onClose={() => setHandoffTarget(null)} title={tr("Record Delivery Handoff")}>
        <form onSubmit={completeHandoff} className="space-y-3">
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Proof Reference")}
            <Input required value={proofRef} onChange={(e) => setProofRef(e.target.value)} />
          </label>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("COD Collected")}
            <Input type="number" required value={codCollected} onChange={(e) => setCodCollected(e.target.value)} />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setHandoffTarget(null)}>{tr("Cancel")}</Button>
            <Button type="submit">{tr("Confirm Handoff")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
