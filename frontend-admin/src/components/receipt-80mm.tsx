"use client";

import React from "react";
import { Printer } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button, Modal } from "@/components/ui";

export interface Receipt80mmData {
  order_no: string;
  currency: string;
  mode: string;
  pay_state: string;
  masked_tender: string;
  gross: string;
  discount: string;
  tax: string;
  total: string;
  placed_at: string;
  lines: { title_en: string; title_km: string; qty: string; net: string }[];
}

export function Receipt80mmModal({ receipt, onClose }: { receipt: Receipt80mmData | null; onClose: () => void }) {
  const { tr } = useAuth();
  return (
    <Modal open={!!receipt} onClose={onClose} title={tr("80mm Thermal Receipt")}>
      {receipt && (
        <div className="space-y-4">
          <div className="mx-auto w-[302px] rounded-xl border border-dashed border-border bg-white p-4 font-mono text-[11px] text-black shadow-sm">
            <div className="text-center border-b border-dashed border-neutral-400 pb-2 mb-2">
              <p className="text-sm font-bold tracking-wide">KAMPUSHOP O2O</p>
              <p className="text-[10px]">វិក្កយបត្រ / RECEIPT</p>
              <p className="font-bold mt-1">#{receipt.order_no}</p>
              <p className="text-[10px] text-neutral-600">{receipt.placed_at.slice(0, 19).replace("T", " ")}</p>
            </div>
            <div className="space-y-1 border-b border-dashed border-neutral-400 pb-2 mb-2">
              {receipt.lines.map((l, i) => (
                <div key={i} className="flex justify-between gap-2">
                  <span className="truncate">
                    {l.qty}x {l.title_en}
                  </span>
                  <span className="shrink-0 tabular-nums">{l.net}</span>
                </div>
              ))}
            </div>
            <div className="space-y-0.5 text-[11px]">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span className="tabular-nums">{receipt.gross} {receipt.currency}</span>
              </div>
              {receipt.discount !== "0" && receipt.discount !== "0.00" && (
                <div className="flex justify-between">
                  <span>Discount</span>
                  <span className="tabular-nums">-{receipt.discount}</span>
                </div>
              )}
              {receipt.tax !== "0" && receipt.tax !== "0.00" && (
                <div className="flex justify-between">
                  <span>Tax</span>
                  <span className="tabular-nums">{receipt.tax}</span>
                </div>
              )}
              <div className="flex justify-between border-t border-dashed border-neutral-400 pt-1 text-xs font-bold">
                <span>TOTAL</span>
                <span className="tabular-nums">{receipt.total} {receipt.currency}</span>
              </div>
            </div>
            <div className="mt-3 border-t border-dashed border-neutral-400 pt-2 text-center text-[10px] text-neutral-600">
              <p>{receipt.mode} · {receipt.masked_tender} · {receipt.pay_state}</p>
              <p className="mt-1">សូមអរគុណ! / Thank you!</p>
            </div>
          </div>
          <div className="no-print flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={onClose}>{tr("Cancel")}</Button>
            <Button type="button" onClick={() => window.print()}>
              <Printer className="size-4" /> {tr("Print 80mm Receipt")}
            </Button>
          </div>
        </div>
      )}
    </Modal>
  );
}
