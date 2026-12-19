"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, CreditCard, MessageSquare, Play, Save, Send, Truck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Badge, Button, Card, Input, Select } from "@/components/ui";
import { apiFetch } from "@/lib/api";

interface IntegrationsView {
  khqr: {
    provider: string;
    merchant_id: string;
    account_ref: string;
    callback_key_configured: boolean;
    callback_key_masked: string;
    webhook_url: string;
    status: string;
  };
  sms: {
    provider: string;
    sender_id: string;
    api_key_configured: boolean;
    api_key_masked: string;
    status: string;
  };
  telegram: {
    bot_username: string;
    bot_token_configured: boolean;
    bot_token_masked: string;
    webhook_secret_configured: boolean;
    webhook_url: string;
    status: string;
  };
  courier: {
    provider: string;
    webhook_secret_configured: boolean;
    webhook_url: string;
    status: string;
  };
}

interface TestResult {
  partner: string;
  ok: boolean;
  mode: string;
  latency_ms: number;
  message: string;
}

export function IntegrationsPanel() {
  const { tr, can } = useAuth();
  const editable = can("settings", "update");
  const [data, setData] = useState<IntegrationsView | null>(null);
  const [msg, setMsg] = useState("");
  const [saving, setSaving] = useState(false);
  const [tests, setTests] = useState<Record<string, TestResult>>({});

  // Editable form state (secrets stay blank unless user rotates them)
  const [khqrProvider, setKhqrProvider] = useState("sandbox");
  const [khqrMerchantId, setKhqrMerchantId] = useState("");
  const [khqrAccountRef, setKhqrAccountRef] = useState("");
  const [khqrKey, setKhqrKey] = useState("");

  const [smsProvider, setSmsProvider] = useState("sandbox");
  const [smsSenderId, setSmsSenderId] = useState("KampuShop");
  const [smsKey, setSmsKey] = useState("");

  const [tgUser, setTgUser] = useState("kampushop_bot");
  const [tgToken, setTgToken] = useState("");
  const [tgSecret, setTgSecret] = useState("");

  const [courierProvider, setCourierProvider] = useState("external_courier");
  const [courierSecret, setCourierSecret] = useState("");

  const syncForm = (v: IntegrationsView) => {
    setData(v);
    setKhqrProvider(v.khqr.provider);
    setKhqrMerchantId(v.khqr.merchant_id);
    setKhqrAccountRef(v.khqr.account_ref);
    setSmsProvider(v.sms.provider);
    setSmsSenderId(v.sms.sender_id);
    setTgUser(v.telegram.bot_username);
    setCourierProvider(v.courier.provider);
  };

  useEffect(() => {
    apiFetch<IntegrationsView>("/settings/integrations")
      .then(syncForm)
      .catch((e) => setMsg(e instanceof Error ? e.message : tr("Failed to load integrations")));
  }, []);

  const saveAll = async () => {
    setSaving(true);
    setMsg("");
    try {
      const payload: Record<string, string> = {
        khqr_provider: khqrProvider,
        khqr_merchant_id: khqrMerchantId,
        khqr_account_ref: khqrAccountRef,
        sms_provider: smsProvider,
        sms_sender_id: smsSenderId,
        telegram_bot_username: tgUser,
        courier_provider: courierProvider,
      };
      if (khqrKey.trim()) payload.khqr_callback_key = khqrKey.trim();
      if (smsKey.trim()) payload.sms_api_key = smsKey.trim();
      if (tgToken.trim()) payload.telegram_bot_token = tgToken.trim();
      if (tgSecret.trim()) payload.telegram_webhook_secret = tgSecret.trim();
      if (courierSecret.trim()) payload.courier_webhook_secret = courierSecret.trim();

      const res = await apiFetch<IntegrationsView>("/settings/integrations", {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      syncForm(res);
      setKhqrKey("");
      setSmsKey("");
      setTgToken("");
      setTgSecret("");
      setCourierSecret("");
      setMsg(tr("Partner integrations saved and encrypted"));
    } catch (e) {
      setMsg(e instanceof Error ? e.message : tr("Save failed"));
    } finally {
      setSaving(false);
    }
  };

  const runTest = async (partner: "khqr" | "sms" | "telegram" | "courier") => {
    try {
      const res = await apiFetch<TestResult>("/settings/integrations/test", {
        method: "POST",
        body: JSON.stringify({ partner }),
      });
      setTests((prev) => ({ ...prev, [partner]: res }));
    } catch (e) {
      setTests((prev) => ({
        ...prev,
        [partner]: { partner, ok: false, mode: "ERROR", latency_ms: 0, message: e instanceof Error ? e.message : tr("Test failed") },
      }));
    }
  };

  if (!data) return <Card className="p-5 text-sm text-muted-foreground">{msg || tr("Loading data...")}</Card>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold">{tr("Partner Integrations")}</h2>
          <p className="text-xs text-muted-foreground">{tr("Configure encrypted production credentials and verify webhook readiness")}</p>
        </div>
        {editable && (
          <Button className="h-9" disabled={saving} onClick={saveAll}>
            <Save className="size-4" /> {saving ? tr("Saving...") : tr("Save Integrations")}
          </Button>
        )}
      </div>

      {msg && <Card className="p-3 text-sm">{msg}</Card>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Bakong / PayWay KHQR */}
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-sm font-semibold">
              <CreditCard className="size-4 text-primary" /> {tr("Bakong / PayWay KHQR")}
            </span>
            <Badge tone={data.khqr.status === "CONFIGURED" ? "success" : "info"}>{data.khqr.status}</Badge>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Provider")}
              <Select disabled={!editable} value={khqrProvider} onChange={(e) => setKhqrProvider(e.target.value)}>
                <option value="sandbox">{tr("Sandbox")}</option>
                <option value="aba_payway">{tr("ABA PayWay")}</option>
                <option value="bakong_khqr">{tr("NBC Bakong KHQR")}</option>
              </Select>
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Merchant ID")}
              <Input disabled={!editable} value={khqrMerchantId} onChange={(e) => setKhqrMerchantId(e.target.value)} placeholder={tr("Merchant ID")} />
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Receiver Account")}
              <Input disabled={!editable} value={khqrAccountRef} onChange={(e) => setKhqrAccountRef(e.target.value)} placeholder={tr("shop@aba")} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Callback Secret")}
              <Input type="password" disabled={!editable} value={khqrKey} onChange={(e) => setKhqrKey(e.target.value)} placeholder={data.khqr.callback_key_masked || tr("Enter secret")} />
            </label>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
            <code className="truncate font-mono text-[11px] text-muted-foreground">{data.khqr.webhook_url}</code>
            <Button variant="secondary" className="h-8 text-xs" onClick={() => runTest("khqr")}>
              <Play className="size-3.5" /> {tr("Test Webhook")}
            </Button>
          </div>
          {tests.khqr && (
            <p className={`text-xs flex items-center gap-1.5 ${tests.khqr.ok ? "text-success" : "text-danger"}`}>
              <CheckCircle2 className="size-3.5 shrink-0" /> {tests.khqr.message} ({tests.khqr.latency_ms}ms)
            </p>
          )}
        </Card>

        {/* SMS OTP Gateway */}
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-sm font-semibold">
              <MessageSquare className="size-4 text-primary" /> {tr("SMS OTP Gateway")}
            </span>
            <Badge tone={data.sms.status === "CONFIGURED" ? "success" : "info"}>{data.sms.status}</Badge>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Provider")}
              <Select disabled={!editable} value={smsProvider} onChange={(e) => setSmsProvider(e.target.value)}>
                <option value="sandbox">{tr("Sandbox (On-screen OTP)")}</option>
                <option value="plasgate">{tr("PlasGate Cambodia")}</option>
                <option value="twilio">{tr("Twilio")}</option>
              </Select>
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Sender ID")}
              <Input disabled={!editable} value={smsSenderId} onChange={(e) => setSmsSenderId(e.target.value)} />
            </label>
          </div>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("API Key")}
            <Input type="password" disabled={!editable} value={smsKey} onChange={(e) => setSmsKey(e.target.value)} placeholder={data.sms.api_key_masked || tr("Enter API key")} />
          </label>
          <div className="flex items-center justify-end pt-1">
            <Button variant="secondary" className="h-8 text-xs" onClick={() => runTest("sms")}>
              <Play className="size-3.5" /> {tr("Test Gateway")}
            </Button>
          </div>
          {tests.sms && (
            <p className={`text-xs flex items-center gap-1.5 ${tests.sms.ok ? "text-success" : "text-danger"}`}>
              <CheckCircle2 className="size-3.5 shrink-0" /> {tests.sms.message} ({tests.sms.latency_ms}ms)
            </p>
          )}
        </Card>

        {/* Telegram Bot & Webhook */}
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-sm font-semibold">
              <Send className="size-4 text-primary" /> {tr("Telegram Bot & Webhook")}
            </span>
            <Badge tone={data.telegram.status === "CONFIGURED" ? "success" : "info"}>{data.telegram.status}</Badge>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Bot Username")}
              <Input disabled={!editable} value={tgUser} onChange={(e) => setTgUser(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Bot Token")}
              <Input type="password" disabled={!editable} value={tgToken} onChange={(e) => setTgToken(e.target.value)} placeholder={data.telegram.bot_token_masked || tr("Enter bot token")} />
            </label>
          </div>
          <label className="block text-xs font-medium text-muted-foreground">
            {tr("Webhook Secret Token")}
            <Input type="password" disabled={!editable} value={tgSecret} onChange={(e) => setTgSecret(e.target.value)} placeholder={tr("Rotate webhook secret")} />
          </label>
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
            <code className="truncate font-mono text-[11px] text-muted-foreground">{data.telegram.webhook_url}</code>
            <Button variant="secondary" className="h-8 text-xs" onClick={() => runTest("telegram")}>
              <Play className="size-3.5" /> {tr("Test Webhook")}
            </Button>
          </div>
          {tests.telegram && (
            <p className={`text-xs flex items-center gap-1.5 ${tests.telegram.ok ? "text-success" : "text-danger"}`}>
              <CheckCircle2 className="size-3.5 shrink-0" /> {tests.telegram.message} ({tests.telegram.latency_ms}ms)
            </p>
          )}
        </Card>

        {/* External Courier Webhook */}
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-sm font-semibold">
              <Truck className="size-4 text-primary" /> {tr("External Courier Webhook")}
            </span>
            <Badge tone={data.courier.status === "CONFIGURED" ? "success" : "info"}>{data.courier.status}</Badge>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Courier Partner")}
              <Input disabled={!editable} value={courierProvider} onChange={(e) => setCourierProvider(e.target.value)} />
            </label>
            <label className="text-xs font-medium text-muted-foreground">
              {tr("Webhook Secret")}
              <Input type="password" disabled={!editable} value={courierSecret} onChange={(e) => setCourierSecret(e.target.value)} placeholder={tr("Rotate courier secret")} />
            </label>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
            <code className="truncate font-mono text-[11px] text-muted-foreground">{data.courier.webhook_url}</code>
            <Button variant="secondary" className="h-8 text-xs" onClick={() => runTest("courier")}>
              <Play className="size-3.5" /> {tr("Test Webhook")}
            </Button>
          </div>
          {tests.courier && (
            <p className={`text-xs flex items-center gap-1.5 ${tests.courier.ok ? "text-success" : "text-danger"}`}>
              <CheckCircle2 className="size-3.5 shrink-0" /> {tests.courier.message} ({tests.courier.latency_ms}ms)
            </p>
          )}
        </Card>
      </div>
    </div>
  );
}
