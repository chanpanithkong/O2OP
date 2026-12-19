import km from "@/lib/locales/km.json";
import zh from "@/lib/locales/zh.json";

export type Lang = "en" | "km" | "zh";

const KM = km as Record<string, string>;
const ZH = zh as Record<string, string>;
let current: Lang = "en";

export function setCurrentLang(l: Lang) {
  current = l;
  if (typeof document !== "undefined") {
    document.documentElement.lang = l;
  }
}

export function getCurrentLang(): Lang {
  return current;
}

export function translate(
  text: string,
  lang: Lang = current,
  vars?: Record<string, string | number | null | undefined>
): string {
  let out = text;
  if (lang === "km" || lang === "zh") {
    const dict = lang === "km" ? KM : ZH;
    const normalized = text.trim().toUpperCase().replace(/\s+/g, "_");
    out = dict[text] ?? dict[text.trim()] ?? dict[normalized] ?? text;
  }
  if (vars) {
    out = out.replace(/\{(\w+)\}/g, (m, k) => (vars[k] ?? m) + "");
  }
  return out;
}

export function tStatus(status: string, lang: Lang = current): string {
  const key = status.toUpperCase();
  if (lang === "km" && KM[key]) return KM[key];
  if (lang === "zh" && ZH[key]) return ZH[key];
  return status.replaceAll("_", " ");
}

export const DICTIONARY = {
  en: {
    appTitle: "KSO",
    appSubtitle: "KampuShop O2O",
    searchPlaceholder: "Search or jump to a page (Ctrl+K)...",
    quickCreate: "Quick Create",
    logout: "Sign Out",
    nav: { dashboard: "Dashboard" },
    common: {
      add: "Add New",
      save: "Save",
      cancel: "Cancel",
      search: "Search...",
      loading: "Loading data...",
      empty: "No records found",
      actions: "Actions",
      status: "Status",
      exportPdf: "Export PDF",
      exportExcel: "Export Excel (.xlsx)",
      totalUsd: "Total (USD)",
      totalKhr: "Total (KHR)",
    },
  },
  km: {
    appTitle: "KSO",
    appSubtitle: "ហាងអនឡាញ និងនៅបញ្ជរ",
    searchPlaceholder: "ស្វែងរក ឬលោតទៅទំព័រ (Ctrl+K)...",
    quickCreate: "បង្កើតថ្មី",
    logout: "ចាកចេញ",
    nav: { dashboard: "ផ្ទាំងគ្រប់គ្រង" },
    common: {
      add: "បន្ថែមថ្មី",
      save: "រក្សាទុក",
      cancel: "បោះបង់",
      search: "ស្វែងរក...",
      loading: "កំពុងផ្ទុកទិន្នន័យ...",
      empty: "មិនមានទិន្នន័យ",
      actions: "សកម្មភាព",
      status: "ស្ថានភាព",
      exportPdf: "ទាញយក PDF",
      exportExcel: "ទាញយក Excel (.xlsx)",
      totalUsd: "សរុប (ដុល្លារ)",
      totalKhr: "សរុប (រៀល)",
    },
  },
  zh: {
    appTitle: "KSO",
    appSubtitle: "KampuShop 线上线下零售平台",
    searchPlaceholder: "搜索或跳转页面 (Ctrl+K)...",
    quickCreate: "快速创建",
    logout: "退出登录",
    nav: { dashboard: "控制台" },
    common: {
      add: "新增",
      save: "保存",
      cancel: "取消",
      search: "搜索...",
      loading: "正在加载数据...",
      empty: "暂无记录",
      actions: "操作",
      status: "状态",
      exportPdf: "导出 PDF",
      exportExcel: "导出 Excel (.xlsx)",
      totalUsd: "合计 (USD)",
      totalKhr: "合计 (KHR)",
    },
  },
} as const;
