"use client";

import React, { useEffect, useState } from "react";
import { Database, Download, Plug, Save, Shield, Sliders } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { IntegrationsPanel } from "@/components/settings/integrations-panel";
import { RbacMatrixPanel } from "@/components/settings/rbac-matrix-panel";
import { Badge, Button, Card, Input, PageHeader, Select, StatCard } from "@/components/ui";
import { apiFetch, downloadFile } from "@/lib/api";

interface Settings {
  org_name_en: string;
  org_name_km: string;
  address: string;
  phone: string;
  email: string;
  vat_tin?: string;
  default_lang: "en" | "km" | "zh";
  exchange_rate_khr: number;
  vat_rate_pct: number;
  khr_rounding_step: number;
  number_prefixes: Record<string, string>;
}

interface SystemHealth {
  status: string;
  version: string;
  environment: string;
  counts: Record<string, number>;
  integrations: Record<string, { status: string; latest?: string | null; archive_count?: number }>;
}

export default function SettingsPage() {
  const { tr, can, setExchangeRate } = useAuth();
  const [tab, setTab] = useState<"profile" | "rbac" | "integrations" | "system">("profile");
  const [s, setS] = useState<Settings | null>(null);
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [msg, setMsg] = useState("");
  const canView = can("settings", "view");
  const editable = can("settings", "update");

  useEffect(() => {
    if (!canView) return;
    apiFetch<Settings>("/settings").then(setS).catch((e) => setMsg(e.message));
    apiFetch<SystemHealth>("/system/health").then(setHealth).catch(() => {});
  }, [canView]);

  if (!canView) {
    return (
      <div className="space-y-4">
        <PageHeader title={tr("Settings")} subtitle={tr("Organisation profile, RBAC permissions matrix, and system backup health")} />
        <Card className="p-6 text-sm text-muted-foreground">{tr("Settings are restricted to Platform Administrators.")}</Card>
      </div>
    );
  }

  const field = (key: keyof Settings, label: string, type = "text") =>
    s ? (
      <label className="text-xs font-medium text-muted-foreground khmer-safe">
        {tr(label)}
        <Input
          type={type}
          disabled={!editable}
          value={String(s[key] ?? "")}
          onChange={(e) => setS({ ...s, [key]: type === "number" ? Number(e.target.value) : e.target.value })}
        />
      </label>
    ) : null;

  const save = async () => {
    if (!s) return;
    setMsg("");
    try {
      const { number_prefixes, ...rest } = s;
      const res = await apiFetch<Settings>("/settings", { method: "PATCH", body: JSON.stringify({ ...rest, number_prefixes }) });
      setS(res);
      setExchangeRate(res.exchange_rate_khr);
      setMsg(tr("Settings saved"));
    } catch (e: unknown) {
      setMsg(e instanceof Error ? e.message : "Save failed");
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={tr("Settings")}
        subtitle={tr("Organisation profile, RBAC permissions matrix, and system backup health")}
        action={
          tab === "profile" && editable ? (
            <Button variant="secondary" className="h-9" onClick={save}>
              <Save className="size-4" /> {tr("Save")}
            </Button>
          ) : null
        }
      />

      {health && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard label="System Status" value={health.status} icon={<Database className="size-4" />} accent="emerald" />
          <StatCard label="Orders Recorded" value={health.counts.orders ?? 0} icon={<Sliders className="size-4" />} accent="emerald" />
          <StatCard label="Backup Archives" value={health.integrations.PG_BACKUP?.archive_count ?? 0} icon={<Download className="size-4" />} accent="emerald" />
          <StatCard label="Audit Log Rows" value={health.counts.audit_logs ?? 0} icon={<Shield className="size-4" />} accent="emerald" />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 border-b border-border pb-3">
        {[
          { id: "profile", label: tr("Organisation Profile"), icon: Sliders },
          { id: "rbac", label: tr("RBAC Matrix"), icon: Shield },
          { id: "integrations", label: tr("Partner Integrations"), icon: Plug },
          { id: "system", label: tr("System & Backup"), icon: Database },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id as "profile" | "rbac" | "integrations" | "system")}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors ${
              tab === id ? "bg-primary text-primary-foreground" : "bg-card text-muted-foreground border border-border hover:text-foreground"
            }`}
          >
            <Icon className="size-3.5" /> {label}
          </button>
        ))}
      </div>

      {msg && <Card className="p-3 text-sm">{msg}</Card>}

      {tab === "profile" && s && (
        <div className="space-y-4">
          <Card className="p-5">
            <h2 className="mb-3 text-sm font-semibold">{tr("Organisation Profile")}</h2>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {field("org_name_en", "Organisation Name (EN)")}
              {field("org_name_km", "Organisation Name (KM)")}
              {field("address", "Address")}
              {field("phone", "Phone")}
              {field("email", "E-mail", "email")}
              {field("vat_tin", "VAT TIN")}
            </div>
          </Card>
          <Card className="p-5">
            <h2 className="mb-3 text-sm font-semibold">{tr("Localisation & Currency")}</h2>
            <div className="grid grid-cols-1 items-end gap-3 md:grid-cols-4">
              <label className="text-xs font-medium text-muted-foreground">
                {tr("Default Language")}
                <Select disabled={!editable} value={s.default_lang} onChange={(e) => setS({ ...s, default_lang: e.target.value as "en" | "km" | "zh" })}>
                  <option value="en">{tr("English")}</option>
                  <option value="km">{tr("Khmer")}</option>
                  <option value="zh">{tr("Chinese")}</option>
                </Select>
              </label>
              {field("exchange_rate_khr", "Exchange Rate (KHR per USD)", "number")}
              {field("vat_rate_pct", "VAT Rate (%)", "number")}
              {field("khr_rounding_step", "KHR Rounding Step", "number")}
            </div>
          </Card>
        </div>
      )}

      {tab === "rbac" && <RbacMatrixPanel />}

      {tab === "integrations" && <IntegrationsPanel />}

      {tab === "system" && (
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold">{tr("System & Backup")}</h2>
              <p className="text-xs text-muted-foreground">Live integrations, PostgreSQL backup archives, and Redis worker status</p>
            </div>
            {can("settings", "manage") && (
              <Button variant="secondary" className="h-9" onClick={() => downloadFile("/system/backup/export", "kampushop_backup.dump.gz")}>
                <Download className="size-4" /> Export Backup
              </Button>
            )}
          </div>
          {health && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {Object.entries(health.integrations).map(([k, v]) => (
                <div key={k} className="rounded-xl border border-border bg-muted/20 p-3.5 flex items-center justify-between">
                  <div>
                    <p className="text-xs font-semibold font-mono">{k}</p>
                    {v.latest && <p className="text-[11px] text-muted-foreground">{v.latest}</p>}
                  </div>
                  <Badge tone={v.status === "ONLINE" || v.status === "ACTIVE" || v.status === "CONFIGURED" ? "success" : "info"}>{v.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
