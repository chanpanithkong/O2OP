"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Activity, BarChart3, Gauge, ShoppingBasket } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Donut, TrendChart } from "@/components/charts";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { DashboardSkeleton } from "@/components/skeletons";
import { Card, PageHeader, Section, StatCard } from "@/components/ui";
import { money, when } from "@/lib/kso";

interface Kpi {
  key: string;
  label: string;
  value: string | number;
  format: string;
  currency: string | null;
  href: string;
  tone: "neutral" | "warning" | "danger";
}

interface Summary {
  period: string;
  kpis: Kpi[];
  series: { label: string; orders: number; revenue_khr: number }[];
  channel_mix: { name: string; value: number }[];
  recent_activity: { action: string; entity_type: string; entity_id: string; created_at: string }[];
}

const PERIODS = ["TODAY", "7D", "MTD", "YTD"] as const;

export default function DashboardPage() {
  const { t, tr, ts, user, activeBranchId } = useAuth();
  const [period, setPeriod] = useState<(typeof PERIODS)[number]>("7D");
  const qs = `period=${period}${activeBranchId ? `&outlet_id=${activeBranchId}` : ""}`;
  const { data, error } = useData<Summary>(`/dashboard/summary?${qs}`, 15000);

  if (!data && !error) return <DashboardSkeleton />;

  const totalOrders = (data?.series ?? []).reduce((s, x) => s + x.orders, 0);

  return (
    <div className="space-y-5">
      <PageHeader
        title={`${tr("Welcome")}, ${user?.full_name_en || t.nav.dashboard}`}
        subtitle={tr("What needs attention now")}
        action={
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex h-9 items-center rounded-lg border border-border bg-muted/40 p-0.5">
              {PERIODS.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setPeriod(p)}
                  className={`h-8 rounded-md px-2.5 text-xs font-medium whitespace-nowrap transition-colors ${
                    period === p ? "bg-card text-foreground shadow-sm ring-1 ring-border" : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
            <Link
              href="/pos"
              className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-border bg-secondary px-3 text-sm font-medium text-secondary-foreground whitespace-nowrap transition-colors hover:bg-secondary/80"
            >
              <ShoppingBasket className="size-4" /> {tr("Counter Sales")}
            </Link>
            <Link
              href="/reports"
              className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-primary px-3 text-sm font-medium text-primary-foreground whitespace-nowrap transition-colors hover:bg-primary/90"
            >
              <BarChart3 className="size-4" /> {tr("Reports & Journal")}
            </Link>
          </div>
        }
      />

      <ErrorNote>{error}</ErrorNote>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {data?.kpis.map((k) => {
          const el = (
            <StatCard
              label={k.label}
              value={k.format === "money" ? money(k.value, k.currency ?? "KHR") : k.value}
              icon={<Gauge className="size-4" />}
              accent={k.tone === "neutral" ? "emerald" : k.tone}
            />
          );
          return k.href ? <Link key={k.key} href={k.href}>{el}</Link> : <div key={k.key}>{el}</div>;
        })}
      </div>

      {data?.kpis.length === 0 && (
        <Card className="p-8 text-center text-sm text-muted-foreground khmer-safe">
          {tr("Nothing to show yet. Apply for a shop, or ask the owner for a duty.")}
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Section title={tr("Order Volume & Revenue")} description={`${period} · ${totalOrders} ${tr("Orders")}`} className="lg:col-span-2">
          <TrendChart
            data={(data?.series ?? []).map((x) => ({ month: x.label, revenue_khr: x.revenue_khr, orders: x.orders }))}
            series={[
              { key: "revenue_khr", label: tr("Revenue (KHR)") },
              { key: "orders", label: tr("Orders") },
            ]}
            currency={false}
          />
        </Section>
        <Section title={tr("Channel Mix")} description="Web · POS · Telegram">
          <Donut data={data?.channel_mix ?? []} centre={String(totalOrders)} sub={tr("Orders")} currency={false} />
        </Section>
      </div>

      <Section title={tr("My recent activity")} flush>
        <ul className="divide-y divide-border px-5 text-sm">
          {data?.recent_activity.map((a, i) => (
            <li key={i} className="flex items-center justify-between gap-3 py-2.5">
              <span className="flex items-center gap-2">
                <Activity className="size-3.5 text-primary" /> <b className="font-medium">{ts(a.action)}</b> · {tr(a.entity_type)}
              </span>
              <span className="text-xs tabular-nums text-muted-foreground">{when(a.created_at)}</span>
            </li>
          ))}
        </ul>
        {data?.recent_activity.length === 0 && <Empty />}
      </Section>
    </div>
  );
}
