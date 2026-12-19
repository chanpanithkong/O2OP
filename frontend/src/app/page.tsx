"use client";

import React from "react";
import Link from "next/link";
import { Activity, Gauge } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Card, PageHeader, Section, StatCard } from "@/components/ui";
import { money, when } from "@/lib/kso";

interface Kpi { key: string; label: string; value: string | number; format: string; currency: string | null; href: string; tone: "neutral" | "warning" | "danger" }
interface Summary { kpis: Kpi[]; recent_activity: { action: string; entity_type: string; entity_id: string; created_at: string }[] }

export default function DashboardPage() {
  const { t, tr, ts, activeBranchId } = useAuth();
  const { data, error } = useData<Summary>(`/dashboard/summary${activeBranchId ? `?outlet_id=${activeBranchId}` : ""}`, 15000);
  return (
    <div className="space-y-5">
      <PageHeader title={t.nav.dashboard} subtitle="What needs attention now" />
      <ErrorNote>{error}</ErrorNote>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {data?.kpis.map((k) => {
          const el = <StatCard label={k.label} value={k.format === "money" ? money(k.value, k.currency ?? "KHR") : k.value} icon={<Gauge className="size-4" />} accent={k.tone === "neutral" ? "emerald" : k.tone} />;
          return k.href ? <Link key={k.key} href={k.href}>{el}</Link> : <div key={k.key}>{el}</div>;
        })}
      </div>
      {data?.kpis.length === 0 && <Card className="p-8 text-center text-sm text-muted-foreground khmer-safe">{tr("Nothing to show yet. Apply for a shop, or ask the owner for a duty.")}</Card>}
      <Section title="My recent activity" flush>
        <ul className="divide-y divide-border px-5 text-sm">
          {data?.recent_activity.map((a, i) => (
            <li key={i} className="flex items-center justify-between gap-3 py-2.5">
              <span className="flex items-center gap-2"><Activity className="size-3.5 text-primary" /> <b className="font-medium">{ts(a.action)}</b> · {tr(a.entity_type)}</span>
              <span className="text-xs text-muted-foreground">{when(a.created_at)}</span>
            </li>
          ))}
        </ul>
        {data?.recent_activity.length === 0 && <Empty />}
      </Section>
    </div>
  );
}
