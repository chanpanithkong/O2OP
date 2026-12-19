"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote } from "@/components/kso";
import { PublicShell } from "@/components/public-shell";
import { type Visit, buyerFetch, visitKey } from "@/lib/kso";

/** Landing page of a printed code: finds the shop, branch and table, then opens the menu. */
export default function EntryPage() {
  const { token } = useParams<{ token: string }>();
  const router = useRouter();
  const { tr } = useAuth();
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    buyerFetch<Visit & { shop: { slug: string }; outlet: { id: string; code: string } }>(`/entry/${encodeURIComponent(token)}`)
      .then((d) => {
        if (!live) return;
        sessionStorage.setItem(visitKey(d.outlet.id), JSON.stringify({ visit_id: d.visit_id, table: d.table }));
        router.replace(`/s/${d.shop.slug}?outlet=${d.outlet.code}`);
      })
      .catch((e) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [token, router]);

  return (
    <PublicShell name="KampuShop">
      {error ? <ErrorNote>{error}</ErrorNote> : <p className="py-16 text-center text-sm text-muted-foreground khmer-safe">{tr("Opening the menu...")}</p>}
    </PublicShell>
  );
}
