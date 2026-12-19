"use client";

import React, { useState } from "react";
import { BookOpen, CheckCircle2, Download, FileSpreadsheet, FileText, Play, Plus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, Button, Card, Input, Modal, PageHeader, Section } from "@/components/ui";
import { apiFetch, downloadFile } from "@/lib/api";

interface ReportItem {
  code: string;
  domain: string;
  name_en: string;
  name_km: string;
  description: string;
}

interface ReportRunOut {
  id: string;
  report_type: string;
  headers: string[];
  rows: (string | number)[][];
  cutoff: string;
}

interface JournalData {
  balanced: boolean;
  trial_balance: { currency: string; total_debit: string; total_credit: string; balanced: boolean }[];
  lines: {
    id: string;
    entry_no: string;
    entry_date: string;
    account_code: string;
    account_name: string;
    debit: string;
    credit: string;
    currency: string;
    source_type: string;
    description: string;
  }[];
}

export default function ReportsPage() {
  const { tr, can, branches, activeBranchId } = useAuth();
  const [mode, setMode] = useState<"explorer" | "journal">("explorer");
  const [domain, setDomain] = useState<string>("ALL");
  const [search, setSearch] = useState("");
  const [activeRun, setActiveRun] = useState<ReportRunOut | null>(null);
  const [running, setRunning] = useState<string | null>(null);
  const [err, setErr] = useState("");
  const [adjOpen, setAdjOpen] = useState(false);
  const [adjAmt, setAdjAmt] = useState("10000");
  const [adjRef, setAdjRef] = useState("REFUND-ADJ-01");
  const [adjDesc, setAdjDesc] = useState("Post-close refund adjustment");

  const meta = useData<{ catalog: ReportItem[] }>("/reports", 60000);
  const journal = useData<JournalData>("/journal", 30000);

  const catalog = (meta.data?.catalog ?? []).filter(
    (c) => (domain === "ALL" || c.domain === domain) && (!search || c.name_en.toLowerCase().includes(search.toLowerCase()) || c.description.toLowerCase().includes(search.toLowerCase()))
  );
  const domains = ["ALL", ...Array.from(new Set((meta.data?.catalog ?? []).map((c) => c.domain)))];

  const runReport = async (code: string) => {
    setErr("");
    setRunning(code);
    try {
      const res = await apiFetch<ReportRunOut>("/reports", {
        method: "POST",
        body: JSON.stringify({ report_type: code, outlet_id: activeBranchId || undefined, format: "csv" }),
      });
      setActiveRun(res);
    } catch (e) {
      setErr(e instanceof Error ? e.message : tr("Report failed"));
    } finally {
      setRunning(null);
    }
  };

  const postAdjustment = async (e: React.FormEvent) => {
    e.preventDefault();
    const shopId = branches[0]?.shop_id;
    if (!shopId) return;
    setErr("");
    try {
      await apiFetch("/journal/adjustments", {
        method: "POST",
        body: JSON.stringify({
          shop_id: shopId,
          outlet_id: activeBranchId || undefined,
          currency: "KHR",
          amount: adjAmt,
          source_ref: adjRef,
          description: adjDesc,
        }),
      });
      setAdjOpen(false);
      await journal.reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : tr("Adjustment failed"));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={tr("Reports & Journal")}
        subtitle={tr("Scoped operational & financial exports (CSV, Excel, A4 PDF) and double-entry trial balance")}
        action={
          <div className="inline-flex h-9 items-center rounded-lg border border-border bg-muted/40 p-0.5">
            <button
              type="button"
              onClick={() => setMode("explorer")}
              className={`h-8 rounded-md px-3 text-xs font-medium whitespace-nowrap ${mode === "explorer" ? "bg-card text-foreground shadow-sm ring-1 ring-border" : "text-muted-foreground"}`}
            >
              {tr("Report Explorer")}
            </button>
            <button
              type="button"
              onClick={() => setMode("journal")}
              className={`h-8 rounded-md px-3 text-xs font-medium whitespace-nowrap ${mode === "journal" ? "bg-card text-foreground shadow-sm ring-1 ring-border" : "text-muted-foreground"}`}
            >
              {tr("Double-Entry Journal")}
            </button>
          </div>
        }
      />

      <ErrorNote>{err || meta.error || journal.error}</ErrorNote>

      {mode === "explorer" ? (
        <>
          <div className="flex flex-wrap items-center gap-2">
            {domains.map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setDomain(d)}
                className={`rounded-full px-3 py-1 text-xs font-medium border transition-colors ${
                  domain === d ? "border-primary bg-primary text-primary-foreground" : "border-border bg-card text-muted-foreground hover:text-foreground"
                }`}
              >
                {tr(d)}
              </button>
            ))}
            <Input
              placeholder={tr("Search...")}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="ml-auto max-w-xs"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {catalog.map((r) => (
              <Card key={r.code} className="flex flex-col justify-between p-4">
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <Badge tone="info">{r.domain}</Badge>
                    <span className="font-mono text-[11px] text-muted-foreground">{r.code}</span>
                  </div>
                  <h3 className="text-sm font-semibold khmer-safe">{r.name_en}</h3>
                  <p className="text-xs text-muted-foreground khmer-safe">{r.description}</p>
                </div>
                <div className="mt-4 flex items-center gap-2">
                  <Button variant="secondary" className="h-8 text-xs" disabled={running === r.code} onClick={() => runReport(r.code)}>
                    <Play className="size-3.5" /> {running === r.code ? tr("Loading data...") : tr("Run Report")}
                  </Button>
                </div>
              </Card>
            ))}
          </div>

          {activeRun && (
            <Section
              title={`${activeRun.report_type} (${activeRun.rows.length})`}
              description={`Cutoff: ${activeRun.cutoff}`}
              actions={
                <div className="flex items-center gap-2">
                  <Button variant="secondary" className="h-8 text-xs" onClick={() => downloadFile(`/reports/${activeRun.id}/download?format=csv`, `${activeRun.report_type.toLowerCase()}.csv`)}>
                    <Download className="size-3.5" /> CSV
                  </Button>
                  <Button variant="secondary" className="h-8 text-xs" onClick={() => downloadFile(`/reports/${activeRun.id}/download?format=xlsx`, `${activeRun.report_type.toLowerCase()}.xlsx`)}>
                    <FileSpreadsheet className="size-3.5" /> Excel
                  </Button>
                  <Button variant="secondary" className="h-8 text-xs" onClick={() => downloadFile(`/reports/${activeRun.id}/download?format=pdf`, `${activeRun.report_type.toLowerCase()}.pdf`)}>
                    <FileText className="size-3.5" /> PDF
                  </Button>
                </div>
              }
              flush
            >
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-border bg-muted/40 text-muted-foreground">
                    <tr>
                      {activeRun.headers.map((h) => (
                        <th key={h} className="px-4 py-2.5 whitespace-nowrap">{tr(h)}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {activeRun.rows.map((row, idx) => (
                      <tr key={idx}>
                        {row.map((cell, ci) => (
                          <td key={ci} className="px-4 py-2 font-mono tabular-nums">{String(cell)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
                {activeRun.rows.length === 0 && <Empty />}
              </div>
            </Section>
          )}
        </>
      ) : (
        <Section
          title={tr("Double-Entry Journal")}
          description={tr("Immutable accounting entries with live currency trial balance check")}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={journal.data?.balanced ? "success" : "danger"}>
                <CheckCircle2 className="mr-1 inline size-3.5" />
                {journal.data?.balanced ? tr("BALANCED") : tr("UNBALANCED")}
              </Badge>
              {(journal.data?.trial_balance ?? []).map((tb) => (
                <Badge key={tb.currency} tone="neutral">
                  {tb.currency}: DR {tb.total_debit} / CR {tb.total_credit}
                </Badge>
              ))}
              {can("settlements", "approve") && (
                <Button variant="secondary" className="h-8 text-xs" onClick={() => setAdjOpen(true)}>
                  <Plus className="size-3.5" /> {tr("Post Adjustment")}
                </Button>
              )}
            </div>
          }
          flush
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
                <tr>
                  <th className="px-4 py-2.5">{tr("Entry #")}</th>
                  <th className="px-4 py-2.5">{tr("Account")}</th>
                  <th className="px-4 py-2.5">{tr("Description")}</th>
                  <th className="px-4 py-2.5 text-right">{tr("Debit")}</th>
                  <th className="px-4 py-2.5 text-right">{tr("Credit")}</th>
                  <th className="px-4 py-2.5">{tr("Currency")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(journal.data?.lines ?? []).map((l) => (
                  <tr key={l.id}>
                    <td className="px-4 py-2.5 font-mono text-xs flex items-center gap-1.5"><BookOpen className="size-3.5 text-primary" /> {l.entry_no}</td>
                    <td className="px-4 py-2.5"><span className="font-mono text-xs text-muted-foreground">{l.account_code}</span> {l.account_name}</td>
                    <td className="px-4 py-2.5 text-muted-foreground">{l.description}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{l.debit}</td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">{l.credit}</td>
                    <td className="px-4 py-2.5 font-mono text-xs">{l.currency}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {(journal.data?.lines ?? []).length === 0 && <Empty />}
          </div>
        </Section>
      )}

      <Modal open={adjOpen} onClose={() => setAdjOpen(false)} title={tr("Post Journal Adjustment")}>
        <form onSubmit={postAdjustment} className="space-y-3">
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Reference")}
            <Input required value={adjRef} onChange={(e) => setAdjRef(e.target.value)} />
          </label>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Amount (KHR)")}
            <Input type="number" required value={adjAmt} onChange={(e) => setAdjAmt(e.target.value)} />
          </label>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Description")}
            <Input required value={adjDesc} onChange={(e) => setAdjDesc(e.target.value)} />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setAdjOpen(false)}>{tr("Cancel")}</Button>
            <Button type="submit">{tr("Post Entry")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
