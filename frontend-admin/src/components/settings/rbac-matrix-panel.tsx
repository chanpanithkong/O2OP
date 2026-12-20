"use client";

import React, { useMemo, useState } from "react";
import { Shield } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { useData } from "@/components/kso";
import { Badge, Card, Tooltip } from "@/components/ui";

interface PermRow {
  module: string;
  can_view: boolean;
  can_create: boolean;
  can_update: boolean;
  can_delete: boolean;
  can_approve: boolean;
  can_reject: boolean;
  can_process: boolean;
  can_export: boolean;
  can_manage: boolean;
}

interface RoleRow {
  id: string;
  code: string;
  name_en: string;
  name_km: string;
  description?: string;
  permissions: PermRow[];
}

function tierFor(p?: PermRow): { code: string; tone: "success" | "info" | "warning" | "neutral"; tip: string } {
  if (!p || !p.can_view) return { code: "—", tone: "neutral", tip: "No access" };
  if (p.can_manage) return { code: "M", tone: "success", tip: "Full manage (V/C/U/D/A/P/E/M)" };
  if (p.can_approve) return { code: "A", tone: "info", tip: "Approve / Review" };
  if (p.can_create || p.can_update || p.can_process) return { code: "W", tone: "warning", tip: "Write / Process" };
  return { code: "V", tone: "neutral", tip: "View only" };
}

const MODULE_LABELS: Record<string, string> = {
  b2b: "B2B",
  pos: "POS",
  qr_codes: "QR Codes",
};

function formatModuleName(mod: string): string {
  if (MODULE_LABELS[mod]) return MODULE_LABELS[mod];
  return mod
    .split("_")
    .map((w) => (w ? w[0].toUpperCase() + w.slice(1) : w))
    .join(" ");
}

export function RbacMatrixPanel() {
  const { tr } = useAuth();
  const { data: roles } = useData<RoleRow[]>("/roles", 60000);
  const [view, setView] = useState<"grid" | "editor" | "directory">("grid");
  const [selectedCode, setSelectedCode] = useState<string>("MERCHANT_OWNER");

  const roleList = roles ?? [];
  const modules = useMemo(() => {
    const s = new Set<string>();
    roleList.forEach((r) => (r.permissions ?? []).forEach((p) => s.add(p.module)));
    return Array.from(s).sort();
  }, [roleList]);

  const activeRole = roleList.find((r) => r.code === selectedCode) ?? roleList[0];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold">{tr("RBAC Matrix")}</h3>
          <p className="text-xs text-muted-foreground">M = Manage · A = Approve · W = Write/Process · V = View · — = None</p>
        </div>
        <div className="inline-flex h-9 items-center rounded-lg border border-border bg-muted/40 p-0.5">
          {(["grid", "editor", "directory"] as const).map((v) => (
            <button
              key={v}
              type="button"
              onClick={() => setView(v)}
              className={`h-8 rounded-md px-3 text-xs font-medium capitalize ${view === v ? "bg-card text-foreground shadow-sm ring-1 ring-border" : "text-muted-foreground"}`}
            >
              {v === "grid" ? "Matrix Grid" : v === "editor" ? "Role Inspector" : "Directory"}
            </button>
          ))}
        </div>
      </div>

      {view === "grid" && (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-muted/40 text-muted-foreground">
              <tr>
                <th className="sticky left-0 bg-muted/40 px-4 py-2.5">{tr("Module")}</th>
                {roleList.map((r) => (
                  <th key={r.code} className="px-3 py-2.5 text-center whitespace-nowrap">{r.name_en}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {modules.map((mod) => (
                <tr key={mod} className="hover:bg-muted/20">
                  <td className="sticky left-0 bg-card px-4 py-2 font-mono font-medium">{formatModuleName(mod)}</td>
                  {roleList.map((r) => {
                    const p = (r.permissions ?? []).find((x) => x.module === mod);
                    const t = tierFor(p);
                    return (
                      <td key={r.code} className="px-3 py-2 text-center">
                        <Tooltip content={`${r.name_en} · ${mod}: ${t.tip}`}>
                          <span><Badge tone={t.tone}>{t.code}</Badge></span>
                        </Tooltip>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {view === "editor" && activeRole && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
          <Card className="p-3 space-y-1.5">
            {roleList.map((r) => {
              const cov = modules.length ? Math.round(((r.permissions ?? []).filter((p) => p.can_view).length / modules.length) * 100) : 0;
              return (
                <button
                  key={r.code}
                  type="button"
                  onClick={() => setSelectedCode(r.code)}
                  className={`w-full rounded-lg p-2.5 text-left text-xs transition-colors ${activeRole.code === r.code ? "bg-accent text-foreground font-semibold" : "hover:bg-muted/40 text-muted-foreground"}`}
                >
                  <div className="flex items-center justify-between">
                    <span>{r.name_en}</span>
                    <span className="font-mono tabular-nums">{cov}%</span>
                  </div>
                  <div className="mt-1.5 h-1 w-full rounded-full bg-muted overflow-hidden">
                    <div className="h-full bg-primary" style={{ width: `${cov}%` }} />
                  </div>
                </button>
              );
            })}
          </Card>
          <Card className="lg:col-span-3 overflow-x-auto p-0">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-muted/40 text-muted-foreground">
                <tr>
                  <th className="px-4 py-2.5">{tr("Module")}</th>
                  {["View", "Create", "Update", "Delete", "Approve", "Process", "Export", "Manage"].map((h) => (
                    <th key={h} className="px-2 py-2.5 text-center">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(activeRole.permissions ?? []).map((p) => (
                  <tr key={p.module}>
                    <td className="px-4 py-2 font-mono">{formatModuleName(p.module)}</td>
                    {[p.can_view, p.can_create, p.can_update, p.can_delete, p.can_approve, p.can_process, p.can_export, p.can_manage].map((on, i) => (
                      <td key={i} className="px-2 py-2 text-center">
                        <span className={`inline-block size-2.5 rounded-full ${on ? "bg-success" : "bg-muted"}`} />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}

      {view === "directory" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {roleList.map((r) => {
            const viewCount = (r.permissions ?? []).filter((p) => p.can_view).length;
            const pct = modules.length ? Math.round((viewCount / modules.length) * 100) : 0;
            return (
              <Card key={r.code} className="p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2 font-semibold text-sm"><Shield className="size-4 text-primary" /> {r.name_en}</span>
                  <Badge tone="info">{r.code}</Badge>
                </div>
                <p className="text-xs text-muted-foreground">{r.description || r.name_km}</p>
                <div className="pt-2 space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-muted-foreground">Module coverage</span>
                    <span className="font-mono tabular-nums">{viewCount} / {modules.length} ({pct}%)</span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
                    <div className="h-full bg-primary" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
