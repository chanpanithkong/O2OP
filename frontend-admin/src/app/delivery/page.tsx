"use client";

import React, { useState } from "react";
import { MapPin, Plus, Truck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, Button, Card, Input, PageHeader, Section } from "@/components/ui";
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
  const { tr, activeBranchId } = useAuth();
  const q = activeBranchId ? `?outlet_id=${activeBranchId}` : "";
  const zones = useData<Zone[]>(`/delivery/zones${q}`, 30000);
  const dispatches = useData<Dispatch[]>(`/delivery/dispatches${q}`, 15000);

  const [lat, setLat] = useState("11.565");
  const [lng, setLng] = useState("104.925");
  const [quoteRes, setQuoteRes] = useState<string>("");

  const testQuote = async () => {
    const outletId = activeBranchId || zones.data?.[0]?.outlet_id;
    if (!outletId) return;
    try {
      const res = await apiFetch<{ eligible: boolean; zone_code?: string; fee?: string; currency?: string; fallback_mode?: string }>("/delivery/quotes", {
        method: "POST",
        body: JSON.stringify({ outlet_id: outletId, mode: "DELIVERY", latitude: Number(lat), longitude: Number(lng), merchandise_subtotal: "18000" }),
      });
      setQuoteRes(
        res.eligible
          ? `${res.zone_code}: ${res.fee} ${res.currency}`
          : `Outside coverage (fallback: ${res.fallback_mode || "NONE"})`
      );
    } catch (e) {
      setQuoteRes(e instanceof Error ? e.message : "Quote error");
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader title={tr("Delivery & Zones")} subtitle={tr("Coverage zones, server-side fee quotes, and rider dispatch tracking")} />
      <ErrorNote>{zones.error || dispatches.error}</ErrorNote>

      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-xs font-medium text-muted-foreground">
            Latitude
            <Input value={lat} onChange={(e) => setLat(e.target.value)} className="mt-1 w-36" />
          </label>
          <label className="text-xs font-medium text-muted-foreground">
            Longitude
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
                <th className="px-4 py-2.5">Code</th>
                <th className="px-4 py-2.5">Zone Name</th>
                <th className="px-4 py-2.5">Khan / Sangkat</th>
                <th className="px-4 py-2.5">Strategy</th>
                <th className="px-4 py-2.5 text-right">Fee</th>
                <th className="px-4 py-2.5">Rev</th>
                <th className="px-4 py-2.5">Status</th>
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
                <th className="px-4 py-2.5">Order</th>
                <th className="px-4 py-2.5">Provider</th>
                <th className="px-4 py-2.5 text-right">COD Due</th>
                <th className="px-4 py-2.5 text-right">COD Collected</th>
                <th className="px-4 py-2.5">Proof</th>
                <th className="px-4 py-2.5">Status</th>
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
                </tr>
              ))}
            </tbody>
          </table>
          {(dispatches.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>
    </div>
  );
}
