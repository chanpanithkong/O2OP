import type { Metadata } from "next";
import localFont from "next/font/local";
import Script from "next/script";
import "./globals.css";
import { AuthProvider } from "@/components/auth-provider";
import { TelegramMiniAppProvider } from "@/components/telegram-miniapp-provider";

const geistSans = localFont({
  src: [{ path: "./fonts/geist-latin.woff2", weight: "100 900" }, { path: "./fonts/geist-latin-ext.woff2", weight: "100 900" }],
  variable: "--font-geist-sans",
  display: "swap",
  fallback: ["ui-sans-serif", "system-ui", "sans-serif"],
});

const geistMono = localFont({
  src: [{ path: "./fonts/geist-mono-latin.woff2", weight: "100 900" }],
  variable: "--font-geist-mono",
  display: "swap",
  fallback: ["ui-monospace", "monospace"],
});

const khmer = localFont({
  src: [{ path: "./fonts/kantumruy-pro-khmer.woff2", weight: "100 700" }],
  variable: "--font-khmer",
  display: "swap",
  fallback: ["Kantumruy Pro", "sans-serif"],
  declarations: [{ prop: "unicode-range", value: "U+1780-17FF, U+19E0-19FF, U+200B-200D, U+25CC" }],
});

export const metadata: Metadata = {
  title: { default: "KampuShop O2O — Order Online & Table QR", template: "%s · KampuShop O2O" },
  description: "Discover local Cambodian shops, browse live menus, estimate delivery fees, and order with KHQR or pickup.",
};

const themeScript = `try{var t=localStorage.getItem("kso_web_theme");if(t)document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} ${khmer.variable} antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-screen bg-background text-foreground font-sans">
        <Script src="https://telegram.org/js/telegram-web-app.js" strategy="beforeInteractive" />
        <AuthProvider>
          <TelegramMiniAppProvider>{children}</TelegramMiniAppProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
