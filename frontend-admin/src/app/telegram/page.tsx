"use client";

import React, { useState } from "react";
import { Bot, ExternalLink, KeyRound, Plus, Send, ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Empty, ErrorNote, useData } from "@/components/kso";
import { Badge, Button, Card, Input, Modal, PageHeader, Section, Select } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { when } from "@/lib/kso";

interface BindingRow {
  id: string;
  purpose: string;
  identity_ref: string | null;
  verified: boolean;
  bot_blocked: boolean;
  verified_at: string | null;
}

interface BotStatus {
  bot_token_configured: boolean;
  webhook_secret_configured: boolean;
  public_web_url: string;
  https_ready: boolean;
  webhook_path: string;
  webhook_url: string;
  miniapp_deep_link_example: string;
}

export default function TelegramPage() {
  const { tr, can, branches, activeBranchId } = useAuth();
  const canViewBindings = can("telegram", "view");
  const canCreateBindings = can("telegram", "create");
  const bindings = useData<BindingRow[]>(canViewBindings ? "/telegram/bindings" : null, 20000);
  const botStatus = useData<BotStatus>("/telegram/bot/status", 60000);

  const [msg, setMsg] = useState("");
  const [open, setOpen] = useState(false);
  const [purpose, setPurpose] = useState("STAFF_GROUP");
  const [challengeToken, setChallengeToken] = useState("");
  const [chatId, setChatId] = useState("-100123456789");
  const [publicHttpsUrl, setPublicHttpsUrl] = useState("https://shop.kampushop.kh");
  const [menuBtnText, setMenuBtnText] = useState("Open KampuShop");
  const [webhookBusy, setWebhookBusy] = useState(false);
  const [webhookResult, setWebhookResult] = useState<string>("");

  const shopId = branches[0]?.shop_id || "";
  const outletId = activeBranchId || branches[0]?.id || undefined;

  const configureWebhook = async (dryRun: boolean) => {
    setWebhookBusy(true);
    setMsg("");
    setWebhookResult("");
    try {
      const res = await apiFetch<{ mode: string; webhook_url: string; miniapp_url: string }>("/telegram/bot/set-webhook", {
        method: "POST",
        body: JSON.stringify({
          public_https_url: publicHttpsUrl,
          set_menu_button: true,
          menu_button_text: menuBtnText,
          dry_run: dryRun,
        }),
      });
      setWebhookResult(`${res.mode}: ${res.webhook_url}`);
      setMsg(
        res.mode === "LIVE"
          ? tr("Telegram webhook and Mini App button registered")
          : tr("Dry-run validated. Set TELEGRAM_BOT_TOKEN in .env to register live")
      );
      await botStatus.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Failed to configure webhook"));
    } finally {
      setWebhookBusy(false);
    }
  };

  const generateChallenge = async () => {
    if (!shopId) return;
    setMsg("");
    try {
      const res = await apiFetch<{ challenge_token: string }>("/telegram/bindings/challenge", {
        method: "POST",
        body: JSON.stringify({ shop_id: shopId, outlet_id: outletId, purpose }),
      });
      setChallengeToken(res.challenge_token);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Failed to create challenge"));
    }
  };

  const verifyChallenge = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await apiFetch("/telegram/bindings", {
        method: "POST",
        body: JSON.stringify({ challenge_token: challengeToken, chat_id: chatId }),
      });
      setOpen(false);
      setChallengeToken("");
      setMsg(tr("Telegram binding verified"));
      await bindings.reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Verification failed"));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={tr("Telegram Ops")}
        subtitle={tr("Verified staff group bindings, deduplicated bot webhooks, and buyer order notifications")}
        action={
          can("telegram", "create") && (
            <Button className="h-9" onClick={() => setOpen(true)}>
              <Plus className="size-4" /> {tr("Bind Telegram Chat")}
            </Button>
          )
        }
      />
      <ErrorNote>{bindings.error || botStatus.error}</ErrorNote>
      {msg && <Card className="p-3 text-sm">{msg}</Card>}

      <Section title={tr("Telegram Mini App & Live Bot Setup")}>
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Badge tone={botStatus.data?.bot_token_configured ? "success" : "warning"}>
              <Bot className="mr-1 inline size-3" />
              {tr("Bot Token")}: {botStatus.data?.bot_token_configured ? tr("Configured") : tr("Not Set")}
            </Badge>
            <Badge tone={botStatus.data?.webhook_secret_configured ? "success" : "warning"}>
              <ShieldCheck className="mr-1 inline size-3" />
              {tr("Webhook Secret")}: {botStatus.data?.webhook_secret_configured ? tr("Configured") : tr("Not Set")}
            </Badge>
            <span className="font-mono text-muted-foreground">
              {tr("Deep Link")}: {botStatus.data?.miniapp_deep_link_example || "https://t.me/YourKampuShopBot?startapp=s_chan-cafe"}
            </span>
          </div>

          <div className="grid gap-3 md:grid-cols-3">
            <label className="text-xs font-medium text-muted-foreground md:col-span-2">
              {tr("Public HTTPS Storefront URL")}
              <Input
                value={publicHttpsUrl}
                onChange={(e) => setPublicHttpsUrl(e.target.value)}
                placeholder={tr("https://shop.yourdomain.com")}
                disabled={!canCreateBindings}
              />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Mini App Menu Button")}
              <Input value={menuBtnText} onChange={(e) => setMenuBtnText(e.target.value)} disabled={!canCreateBindings} />
            </label>
          </div>

          {can("telegram", "create") && (
            <div className="flex flex-wrap items-center gap-2">
              <Button type="button" variant="secondary" disabled={webhookBusy} onClick={() => configureWebhook(true)}>
                {tr("Validate Dry-Run")}
              </Button>
              <Button type="button" disabled={webhookBusy} onClick={() => configureWebhook(false)}>
                <ExternalLink className="size-4" /> {tr("Register Live Webhook & Mini App")}
              </Button>
              {webhookResult && <code className="rounded bg-muted px-2 py-1 text-xs">{webhookResult}</code>}
            </div>
          )}

          <div className="rounded-xl border border-border bg-muted/30 p-3 text-xs text-muted-foreground space-y-1">
            <p className="font-medium text-foreground">{tr("BotFather Quick Checklist")}</p>
            <p>1. {tr("Create bot in @BotFather (/newbot) and set TELEGRAM_BOT_TOKEN in .env")}</p>
            <p>2. {tr("Run /newapp in @BotFather pointing to your HTTPS storefront URL")}</p>
            <p>3. {tr("Click Register Live Webhook & Mini App above to bind /api/v1/webhooks/telegram")}</p>
            <p>4. {tr("Send /start TG-<token> in any staff group to auto-verify group alerts")}</p>
          </div>
        </div>
      </Section>

      <Section title={tr("Verified Telegram Bindings")} flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs text-muted-foreground">
              <tr>
                <th className="px-4 py-2.5">{tr("Purpose")}</th>
                <th className="px-4 py-2.5">{tr("Identity Ref")}</th>
                <th className="px-4 py-2.5">{tr("Verified")}</th>
                <th className="px-4 py-2.5">{tr("Bot Status")}</th>
                <th className="px-4 py-2.5">{tr("Verified At")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(bindings.data ?? []).map((b) => (
                <tr key={b.id}>
                  <td className="px-4 py-2.5 font-medium flex items-center gap-1.5"><Send className="size-3.5 text-primary" /> {b.purpose}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">{b.identity_ref || tr("Staff Group")}</td>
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

      <Modal open={open} onClose={() => setOpen(false)} title={tr("Bind Telegram Chat")}>
        <div className="space-y-3">
          <div className="flex items-end gap-2">
            <label className="flex-1 text-xs font-medium text-muted-foreground">
              {tr("Purpose")}
              <Select value={purpose} onChange={(e) => setPurpose(e.target.value)}>
                <option value="STAFF_GROUP">{tr("Staff Group")}</option>
                <option value="BUYER_PRIVATE">{tr("Buyer Private")}</option>
              </Select>
            </label>
            <Button type="button" variant="secondary" className="h-9" onClick={generateChallenge}>
              <KeyRound className="size-4" /> {tr("Generate Token")}
            </Button>
          </div>
          {challengeToken && (
            <form onSubmit={verifyChallenge} className="space-y-3 rounded-xl border border-border bg-muted/30 p-3">
              <div className="text-xs">
                <span className="text-muted-foreground">{tr("Challenge Token")}: </span>
                <code className="font-mono font-semibold text-primary">{challengeToken}</code>
              </div>
              <label className="block text-xs font-medium text-muted-foreground">
                {tr("Telegram Chat ID")}
                <Input required value={chatId} onChange={(e) => setChatId(e.target.value)} />
              </label>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{tr("Cancel")}</Button>
                <Button type="submit">{tr("Verify Binding")}</Button>
              </div>
            </form>
          )}
        </div>
      </Modal>
    </div>
  );
}
