import { ApiError, errorFrom, getApiBase } from "@/lib/api";
import { getCurrentLang } from "@/lib/i18n";

/** Amounts arrive as decimal strings. They are only formatted here, never added up. */
export function money(v: string | number | null | undefined, currency = "KHR"): string {
  if (v === null || v === undefined || v === "") return "—";
  const [whole, cents] = String(v).split(".");
  const sign = whole.startsWith("-") ? "-" : "";
  const digits = whole.replace("-", "").replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return currency === "USD" ? `${sign}$${digits}.${(cents ?? "").padEnd(2, "0").slice(0, 2)}` : `${sign}${digits}${cents && Number(cents) ? `.${cents}` : ""} ៛`;
}

export function when(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-GB", { timeZone: "Asia/Phnom_Penh", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function clockTime(iso: string | null | undefined): string {
  return iso ? new Date(iso).toLocaleTimeString("en-GB", { timeZone: "Asia/Phnom_Penh", hour: "2-digit", minute: "2-digit" }) : "—";
}

type Named = Record<string, unknown>;
/** Khmer or English text of a record, with the other language as a fallback. */
export function pick(o: object | null | undefined, field: string): string {
  if (!o) return "";
  const r = o as Named;
  const km = r[`${field}_km`] as string | undefined;
  const en = r[`${field}_en`] as string | undefined;
  return (getCurrentLang() === "km" ? km || en : en || km) || "";
}

export const json = (method: string, body?: unknown, key?: string): RequestInit => ({
  method,
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  ...(key ? { headers: { "Idempotency-Key": key } } : {}),
});

export const qrImage = (text: string) => `${getApiBase()}/qr.svg?data=${encodeURIComponent(text)}`;
export const photo = (ref: string) => `${getApiBase()}/media/products/${ref}`;

// ------------------------------------------------------------------------------------------------ customers
const read = (k: string) => (typeof window === "undefined" ? null : localStorage.getItem(k));
let guestPromise: Promise<string> | null = null;

/** Customers carry an anonymous token; signing in with a phone adds an account on top of it. */
async function guestToken(): Promise<string> {
  const saved = read("kso.guest");
  if (saved) return saved;
  guestPromise ??= fetch(`${getApiBase()}/auth/guest`, { method: "POST" })
    .then(async (r) => {
      const j = await r.json();
      if (!r.ok) throw errorFrom(r.status, j);
      localStorage.setItem("kso.guest", j.data.guest_token);
      return j.data.guest_token as string;
    })
    .finally(() => {
      guestPromise = null;
    });
  return guestPromise;
}

export function setBuyer(access: string, refresh: string) {
  localStorage.setItem("kso.buyer", access);
  localStorage.setItem("kso.buyer_refresh", refresh);
}
export function clearBuyer() {
  localStorage.removeItem("kso.buyer");
  localStorage.removeItem("kso.buyer_refresh");
}

let refreshing: Promise<void> | null = null;
async function refreshBuyer() {
  refreshing ??= fetch(`${getApiBase()}/auth/buyer/refresh`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: read("kso.buyer_refresh") }) })
    .then(async (r) => {
      if (r.ok) {
        const { data } = await r.json();
        setBuyer(data.access_token, data.refresh_token);
      } else clearBuyer();
    })
    .finally(() => {
      refreshing = null;
    });
  await refreshing;
}

export async function buyerFetch<T>(path: string, options: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  let res: Response;
  try {
    headers.set("X-Guest-Token", await guestToken());
    const access = read("kso.buyer");
    if (access) headers.set("Authorization", `Bearer ${access}`);
    res = await fetch(`${getApiBase()}${path}`, { ...options, headers });
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError(0, "ERR_NETWORK", getCurrentLang() === "km" ? "គ្មានអ៊ីនធឺណិត។ សូមព្យាយាមម្តងទៀត។" : "No connection. Please try again.");
  }
  if (res.status === 401 && retry && read("kso.buyer")) {
    await refreshBuyer();
    return buyerFetch<T>(path, options, false);
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw errorFrom(res.status, body);
  return body.data as T;
}

/** Inside Telegram the signed launch data comes from Telegram.WebApp.initData or the URL hash; the server checks the signature. */
export async function telegramSignIn(): Promise<void> {
  const tgInit = (window as unknown as { Telegram?: { WebApp?: { initData?: string } } }).Telegram?.WebApp?.initData;
  const data = tgInit || new URLSearchParams(window.location.hash.slice(1)).get("tgWebAppData");
  if (!data || read("kso.buyer")) return;
  const d = await buyerFetch<{ access_token: string; refresh_token: string }>("/auth/telegram", json("POST", { init_data: data }));
  setBuyer(d.access_token, d.refresh_token);
}

/** The table a customer scanned, kept for this branch until the visit ends on the server. */
export interface Visit { visit_id: string; table: { id: string; label: string } | null }
export const visitKey = (outletId: string) => `kso.visit.${outletId}`;
export function savedVisit(outletId: string): Visit | null {
  try {
    return JSON.parse(sessionStorage.getItem(visitKey(outletId)) || "null");
  } catch {
    return null;
  }
}

// ------------------------------------------------------------------------------------------------ shared shapes
export interface OptionName { ref: string; name_km: string; name_en: string }
export interface Choice { code: string; name_km: string; name_en: string; price: string | Record<string, string>; active?: boolean }
export interface ModifierGroup { group_code: string; name_km: string; name_en: string; min_count: number; max_count: number; choices: Choice[] }
export interface PricedLine { key: string; sku_id: string; sku: string | null; qty: string; title_km: string | null; title_en: string | null; attributes: Record<string, string>; options: OptionName[]; image_ref: string | null; unit_price: string | null; gross: string | null; problem: string | null }
export interface Basket { lines: PricedLine[]; gross: string; discount: string; tax: string; total: string; currency: string; problems: { key: string; sku: string; reason: string }[] }
export interface ShopSku { id: string; code: string; attributes: Record<string, string>; unit: string; price: string; left: string | null }
export interface ShopItem { id: string; title_km: string; title_en: string; description_km: string; description_en: string; category: string; image_ref: string | null; skus: ShopSku[]; modifiers: ModifierGroup[]; draft: boolean }
export interface IntentView { id: string; order_id: string; state: string; amount: string; currency: string; payee: string; reference: string; qr: string | null; expires_at: string; seconds_left: number; sandbox: boolean; pay_state?: string; fulfillment?: string }
export interface OrderLine { id: string; sku: string; title_km: string; title_en: string; attributes: Record<string, string>; options: OptionName[]; qty: string; fulfilled: string; removed: boolean; unit_price: string; gross: string; net: string }
export interface Issue { id: string; order_id: string | null; order_no?: string | null; kind: string; reason: string; state: string; remedy: string | null; lines: { id: string; title_km: string; title_en: string; qty: string; net: string }[]; version: number; created_at: string }
export interface OrderView {
  id: string; order_no: string; outlet_id: string; outlet: string; outlet_name_km: string; outlet_name_en: string; source: string; mode: string; table_id: string | null; table: string | null; currency: string; tender: string;
  pay_state: string; fulfillment: string; exception_state: string; gross: string; discount: string; tax: string; total: string; note: string | null; placed_at: string; version: number;
  promise_at: string | null; original_promise_at: string | null; lines: OrderLine[]; contact_name?: string | null; contact_phone?: string | null;
  events?: { seq: number; kind: string; reason: string | null; at: string; previous?: string | null; next?: string | null }[]; issues?: Issue[]; payment?: IntentView | null;
  refunds?: { id: string; amount: string; state: string; reason: string }[]; has_receipt?: boolean; shop?: { slug: string; name_km: string; name_en: string }; can_cancel?: boolean; pickup_code?: string | null;
  payments?: { id: string; method: string; amount: string; status: string; at: string }[]; tickets?: { id: string; station: string; state: string }[];
}
export interface ReceiptContent {
  shop_km: string; shop_en: string; outlet: string; outlet_km: string; outlet_en: string; address: string; phone: string; order_no: string; mode: string; table: string | null; time: string; currency: string;
  lines: { title_km: string; title_en: string; qty: string; unit_price: string; options: OptionName[]; attributes: Record<string, string>; gross: string }[];
  gross: string; discount: string; tax: string; total: string; tenders: { method: string; amount: string; ref: string }[]; received: string | null; change: string | null;
}
export interface ReceiptData { order_no: string; copy: boolean; copies: number; checksum: string; content: ReceiptContent }

/** "M · Less sugar" under an item's name. */
export function detail(x: { attributes: Record<string, string>; options?: OptionName[] }): string {
  return [...Object.values(x.attributes || {}), ...(x.options || []).map((o) => pick(o, "name"))].filter(Boolean).join(" · ");
}
