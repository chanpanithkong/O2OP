"use client";

import React, { useEffect, useRef, useState } from "react";
import { Check, ChevronDown } from "lucide-react";
import type { Lang } from "@/lib/i18n";

function FlagSvg({ code }: { code: Lang }) {
  if (code === "km") {
    return (
      <svg viewBox="0 0 24 16" className="h-3.5 w-5 shrink-0 rounded-[2px] ring-1 ring-black/10" aria-hidden="true">
        <rect width="24" height="16" fill="#032EA1" />
        <rect y="4" width="24" height="8" fill="#E00025" />
        <path d="M8 11V9h1V7.5l1-1 1 1V9h2V7.5l1-1 1 1V9h1v2H8z" fill="#FFF" />
      </svg>
    );
  }
  if (code === "zh") {
    return (
      <svg viewBox="0 0 24 16" className="h-3.5 w-5 shrink-0 rounded-[2px] ring-1 ring-black/10" aria-hidden="true">
        <rect width="24" height="16" fill="#DE2910" />
        <polygon points="5,2.5 5.7,4.7 8,4.7 6.1,6 6.8,8.2 5,6.9 3.2,8.2 3.9,6 2,4.7 4.3,4.7" fill="#FFDE00" />
        <circle cx="9.5" cy="2.6" r="0.65" fill="#FFDE00" />
        <circle cx="10.8" cy="4.2" r="0.65" fill="#FFDE00" />
        <circle cx="10.8" cy="6.2" r="0.65" fill="#FFDE00" />
        <circle cx="9.5" cy="7.8" r="0.65" fill="#FFDE00" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 24 16" className="h-3.5 w-5 shrink-0 rounded-[2px] ring-1 ring-black/10" aria-hidden="true">
      <rect width="24" height="16" fill="#012169" />
      <path d="M0,0 L24,16 M24,0 L0,16" stroke="#FFF" strokeWidth="3" />
      <path d="M0,0 L24,16 M24,0 L0,16" stroke="#C8102E" strokeWidth="1.4" />
      <path d="M12,0 V16 M0,8 H24" stroke="#FFF" strokeWidth="5" />
      <path d="M12,0 V16 M0,8 H24" stroke="#C8102E" strokeWidth="2.8" />
    </svg>
  );
}

const OPTIONS: { code: Lang; short: string; label: string }[] = [
  { code: "en", short: "EN", label: "English" },
  { code: "km", short: "KM", label: "ភាសាខ្មែរ" },
  { code: "zh", short: "ZH", label: "中文" },
];

export function LanguageSwitcher({ lang, onChange }: { lang: Lang; onChange: (l: Lang) => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey, true);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey, true);
    };
  }, [open]);

  const active = OPTIONS.find((o) => o.code === lang) ?? OPTIONS[0];

  return (
    <div ref={ref} className="relative shrink-0">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="flex h-10 items-center gap-1.5 whitespace-nowrap rounded-full border border-border bg-card px-3 text-xs font-medium text-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.04)] transition-colors hover:bg-muted/60"
      >
        <FlagSvg code={active.code} />
        <span>{active.short}</span>
        <ChevronDown className="size-3.5 text-muted-foreground" />
      </button>
      {open && (
        <div
          role="listbox"
          className="absolute right-0 z-[130] mt-1.5 w-40 rounded-xl border border-border bg-popover p-1 text-popover-foreground shadow-lg"
        >
          {OPTIONS.map((o) => (
            <button
              key={o.code}
              type="button"
              role="option"
              aria-selected={o.code === lang}
              onClick={() => {
                onChange(o.code);
                setOpen(false);
              }}
              className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors hover:bg-muted"
            >
              <FlagSvg code={o.code} />
              <span className="khmer-safe">{o.label}</span>
              {o.code === lang && <Check className="ml-auto size-3.5 text-primary" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
