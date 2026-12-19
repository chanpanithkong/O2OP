"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, FormModal, NoBranch, Status, TD, Table, useBranch, useData } from "@/components/kso";
import { Button, Card, PageHeader } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { json, pick, when } from "@/lib/kso";

interface Duty { id: string; user_id: string; username: string; full_name_en: string; full_name_km: string | null; phone: string; role: string; outlet_id: string | null; outlet: string | null; start_at: string; end_at: string | null; state: string }
const ROLES: [string, string][] = [["CASHIER", "Cashier"], ["KITCHEN", "Kitchen / Packing"], ["FINANCE", "Finance Officer"], ["MERCHANT_OWNER", "Merchant Owner"]];

export default function StaffPage() {
  const { can, tr, branches, user } = useAuth();
  const shopId = useBranch()?.shop_id;
  const { data, error, reload } = useData<Duty[]>(shopId ? `/shops/${shopId}/staff` : null);
  const [d, setD] = useState<{ kind: "new" } | { kind: "duty"; x: Duty } | { kind: "revoke"; x: Duty } | null>(null);
  if (!shopId) return <NoBranch />;
  const dutyFields = [
    { name: "role", label: "Duty", type: "select" as const, options: ROLES.map(([value, l]) => ({ value, label: tr(l) })), half: true },
    { name: "outlet_id", label: "Branch", type: "select" as const, optional: true, options: branches.filter((b) => b.shop_id === shopId).map((b) => ({ value: b.id, label: `${b.code} ${pick(b, "name")}` })), half: true, hint: "Empty means every branch" },
    { name: "end_at", label: "Ends on", type: "datetime-local" as const, optional: true },
  ];
  const duty = (v: Record<string, string>) => ({ role: v.role, outlet_id: v.outlet_id || null, end_at: v.end_at ? new Date(v.end_at).toISOString() : null });
  return (
    <div className="space-y-5">
      <PageHeader title="Staff Duties" subtitle="Who may do what, at which branch and until when" action={can("shops", "manage") && <Button onClick={() => setD({ kind: "new" })}><Plus className="size-4" /> {tr("Add staff")}</Button>} />
      <ErrorNote>{error}</ErrorNote>
      <Card>
        <Table head={["Name", "Duty", "Branch", "From", "Until", "Status", ""]} empty={data?.length === 0}>
          {data?.map((x) => (
            <tr key={x.id}>
              <td className={TD}><b className="font-medium khmer-safe">{pick(x, "full_name")}</b><span className="block text-xs text-muted-foreground">{x.username} · {x.phone}</span></td>
              <td className={TD}>{tr(ROLES.find(([r]) => r === x.role)?.[1] ?? x.role)}</td>
              <td className={TD}>{x.outlet ?? tr("All Branches")}</td>
              <td className={TD}>{when(x.start_at)}</td>
              <td className={TD}>{when(x.end_at)}</td>
              <td className={TD}><Status value={x.state} /></td>
              <td className={`${TD} space-x-2 text-right whitespace-nowrap`}>
                {can("shops", "manage") && <Button size="sm" variant="outline" onClick={() => setD({ kind: "duty", x })}>{tr("Add duty")}</Button>}
                {can("shops", "manage") && ["ACTIVE", "SCHEDULED"].includes(x.state) && x.user_id !== user?.id && <Button size="sm" variant="danger" onClick={() => setD({ kind: "revoke", x })}>{tr("End duty")}</Button>}
              </td>
            </tr>
          ))}
        </Table>
      </Card>
      {d?.kind === "new" && <FormModal title="Add staff" submit="Create" fields={[
        { name: "full_name_en", label: "Full Name (EN)", half: true }, { name: "full_name_km", label: "Full Name (KM)", optional: true, half: true },
        { name: "username", label: "Username", half: true }, { name: "phone", label: "Phone", type: "tel", half: true },
        { name: "email", label: "E-mail", type: "email" }, { name: "password", label: "First password", type: "password", hint: "At least 8 characters with a capital letter, a number and a symbol" }, ...dutyFields,
      ]} onClose={() => setD(null)} onSubmit={async (v) => { await apiFetch(`/shops/${shopId}/staff`, json("POST", { username: v.username, email: v.email, password: v.password, full_name_en: v.full_name_en, full_name_km: v.full_name_km || null, phone: v.phone, ...duty(v) })); await reload(); }} />}
      {d?.kind === "duty" && <FormModal title="Add duty" intro={pick(d.x, "full_name")} fields={dutyFields} onClose={() => setD(null)} onSubmit={async (v) => { await apiFetch("/grants", json("POST", { user_id: d.x.user_id, shop_id: shopId, ...duty(v) })); await reload(); }} />}
      {d?.kind === "revoke" && <FormModal title="End duty" intro="Access stops at once, also on devices already signed in." submit="End duty" danger fields={[{ name: "reason", label: "Reason" }]} onClose={() => setD(null)} onSubmit={async (v) => { await apiFetch(`/grants/${d.x.id}/revoke`, json("POST", v)); await reload(); }} />}
    </div>
  );
}
