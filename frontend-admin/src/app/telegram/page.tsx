"use client";

import React from "react";
import { Send } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, PageHeader, Section } from "@/components/ui";
import { when } from "@/lib/kso";

interface BindingRow {
  id: string;
  purpose: string;
  identity_ref: string | null;
  verified: boolean;
  bot_blocked: boolean;
  verified_at: string | null;
}

export default function TelegramPage() {
  const { tr } = useAuth();
  const bindings = useData<BindingRow[]>("/telegram/bindings", 20000);

  return (
    <div className="space-y-5">
      <PageHeader title={tr("Telegram Ops")} subtitle={tr("Verified staff group bindings, deduplicated bot webhooks, and buyer order notifications")} />
      <ErrorNote>{bindings.error}</ErrorNote>

      <Section title={tr("Verified Telegram Bindings")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">Purpose</th>
                <th className="px-4 py-2.5">Identity Ref</th>
                <th className="px-4 py-2.5">Verified</th>
                <th className="px-4 py-2.5">Bot Status</th>
                <th className="px-4 py-2.5">Verified At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(bindings.data ?? []).map((b) => (
                <tr key={b.id}>
                  <td className="px-4 py-2.5 font-medium flex items-center gap-1.5"><Send className="size-3.5 text-primary" /> {b.purpose}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">{b.identity_ref || "Staff Group"}</td>
                  <td className="px-4 py-2.5"><Badge tone={b.verified ? "success" : "warning"}>{b.verified ? "VERIFIED" : "PENDING"}</Badge></td>
                  <td className="px-4 py-2.5"><Badge tone={b.bot_blocked ? "danger" : "info"}>{b.bot_blocked ? "BLOCKED" : "ACTIVE"}</Badge></td>
                  <td className="px-4 py-2.5 text-xs text-muted-foreground">{b.verified_at ? when(b.verified_at) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {(bindings.data ?? []).length === 0 && <Empty />}
        </div>
      </Section>
    </div>
  );
}
