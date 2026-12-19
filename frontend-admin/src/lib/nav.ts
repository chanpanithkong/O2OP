import type { LucideIcon } from "lucide-react";
import {
  BarChart3, Bell, Boxes, Building2, ChefHat, ClipboardList, FileUp, Gift, LayoutDashboard, QrCode, Receipt, ScrollText, Send, Settings, ShieldCheck, ShoppingBasket, Store, StoreIcon, Tags, Truck, UserCog, Users, Wallet, WalletCards,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  module: string;
}

export interface NavGroup {
  key: string;
  label: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    key: "main",
    label: "Main",
    items: [{ href: "/", label: "Dashboard", icon: LayoutDashboard, module: "dashboard" }],
  },
  {
    key: "sell",
    label: "Selling",
    items: [
      { href: "/orders", label: "Orders", icon: ClipboardList, module: "orders" },
      { href: "/kitchen", label: "Kitchen & Packing", icon: ChefHat, module: "kitchen" },
      { href: "/delivery", label: "Delivery & Zones", icon: Truck, module: "delivery" },
      { href: "/pos", label: "Counter Sales", icon: ShoppingBasket, module: "pos" },
      { href: "/shifts", label: "Drawer Shifts", icon: WalletCards, module: "shifts" },
    ],
  },
  {
    key: "goods",
    label: "Goods",
    items: [
      { href: "/catalog", label: "Catalog", icon: Tags, module: "catalog" },
      { href: "/imports", label: "Menu Import", icon: FileUp, module: "catalog:manage" },
      { href: "/inventory", label: "Inventory", icon: Boxes, module: "inventory" },
      { href: "/loyalty", label: "Loyalty & Offers", icon: Gift, module: "loyalty" },
    ],
  },
  {
    key: "money",
    label: "Money",
    items: [
      { href: "/payments", label: "Payments & Refunds", icon: Wallet, module: "payments" },
      { href: "/settlements", label: "COD & Settlements", icon: Receipt, module: "settlements" },
      { href: "/b2b", label: "Company Purchasing", icon: Building2, module: "b2b" },
      { href: "/reports", label: "Reports & Journal", icon: BarChart3, module: "reports" },
    ],
  },
  {
    key: "shop",
    label: "Shop Setup",
    items: [
      { href: "/merchants", label: "Merchant Applications", icon: Store, module: "merchants" },
      { href: "/shops", label: "Shops & Branches", icon: StoreIcon, module: "shops" },
      { href: "/qr-codes", label: "QR Codes", icon: QrCode, module: "qr_codes" },
      { href: "/telegram", label: "Telegram Ops", icon: Send, module: "telegram" },
      { href: "/staff", label: "Staff Duties", icon: UserCog, module: "shops" },
    ],
  },
  {
    key: "admin",
    label: "Administration",
    items: [
      { href: "/users", label: "Users & Roles", icon: Users, module: "users" },
      { href: "/audit-logs", label: "Audit Log", icon: ScrollText, module: "users" },
      { href: "/notifications", label: "Notifications", icon: Bell, module: "notifications" },
      { href: "/settings", label: "Settings", icon: Settings, module: "settings" },
    ],
  },
];

export const QUICK_ACTIONS: { href: string; label: string; module: string }[] = [
  { href: "/pos", label: "Counter Sale", module: "pos" },
  { href: "/catalog?create=1", label: "New Product", module: "catalog" },
  { href: "/reports", label: "Run Report", module: "reports" },
  { href: "/users?create=1", label: "New User", module: "users" },
];

export const SEARCH_PREFIX_ROUTES: { prefix: string; href: string }[] = [
  { prefix: "ORD", href: "/orders" },
  { prefix: "INV", href: "/b2b" },
  { prefix: "JE", href: "/reports" },
];

export const SEARCH_FALLBACK_ROUTE = "/orders";
export const ROLE_BADGE_ICON = ShieldCheck;
