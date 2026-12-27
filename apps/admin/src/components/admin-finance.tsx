"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { count, day, money, plural, type PageOf, type Row } from "@afrivexis/shared";
import { Pages, Table, Tabs, useSend, type AdminProps } from "./admin";
import { Charts } from "./admin-insights";
import { Head } from "@afrivexis/ui/area";
import { Act, useLoad, View } from "@afrivexis/ui/client";
import Link from "@afrivexis/ui/link";
import { Badge, Empty, Note } from "@afrivexis/ui/ui";

const month = (m: string) => new Date(`${m}-15`).toLocaleDateString("en-ZA", { month: "short", year: "numeric" });
export function Finance({ can }: AdminProps) {
  const l = useLoad("/admin/finance");
  return <><Head title="Money overview" intro="Who has which plan, and what the plans are worth at their agreed price.">{can("plans.manage") && <Link className="btn btn-line" href="/admin/plans">Plans and prices</Link>}</Head><Charts part="money" /><h2 className="mb-3 mt-10">What the plans are worth</h2><View from={l}>{(d) => { const by: Record<string, number> = {}; for (const p of d.plans) by[p.currency] = (by[p.currency] ?? 0) + p.month_minor; const sum = (k: string) => d.plans.reduce((n: number, p: Row) => n + p[k], 0); return <>
    {!d.selling && <div className="mb-6"><Note title="Plans are not on sale yet">Nobody can buy one until Billing is on, so the amounts below are what the plans would be worth. They are not income.</Note></div>}
    <dl className="grid grid-cols-2 gap-3 xl:grid-cols-4">{[["Worth each month", Object.entries(by).filter(([, v]) => v).map(([c, v]) => money(v / 100, c)).join(", ") || "Nothing yet"], ["Members with a plan", count(sum("active"))], ["Given by staff, not paid", count(sum("given"))], ["Ending within 30 days", count(sum("ending"))]].map(([k, v]) => <div key={k} className="card flex flex-col-reverse justify-end"><dt className="text-[.95rem] text-soft">{k}</dt><dd className="font-head text-[1.4rem] font-semibold tabular-nums">{v}</dd></div>)}</dl>
    {!!d.questions && <p className="mt-4">{plural(d.questions, "payment question is", "payment questions are")} open at the <Link className="link" href="/admin/support">help desk</Link>.</p>}
    <section className="mt-10"><h2>Plans</h2><Table head={["Plan", "Price", "Members", "First members", "Worth each month"]}>{d.plans.map((p: Row) => <tr key={p.code}><td className="font-semibold">{p.name}</td><td className="whitespace-nowrap">{p.price_minor == null ? "By quote" : p.price_minor ? money(p.price_minor / 100, p.currency) : "Free"}</td><td className="tabular-nums">{count(p.active)}</td><td className="tabular-nums">{count(p.founding)}</td><td className="whitespace-nowrap tabular-nums">{money(p.month_minor / 100, p.currency)}</td></tr>)}</Table></section>
    <Holders plans={d.plans} bill={can("invoices.manage")} />
    <section className="mt-10"><h2>Month by month</h2><Table head={["Month", "Started", "Ended"]}>{[...d.months].reverse().map((m: Row) => <tr key={m.month}><td>{month(m.month)}</td><td className="tabular-nums">{m.started}</td><td className="tabular-nums">{m.ended}</td></tr>)}</Table></section></>; }}</View></>;
}
function Holders({ plans, bill }: { plans: Row[]; bill: boolean }) {
  const router = useRouter(), send = useSend(), [f, set] = useState({ status: "active", plan: "", page: 1 }), l = useLoad<PageOf>(`/admin/finance/subscriptions?status=${f.status}&page=${f.page}${f.plan && `&plan=${f.plan}`}`);
  return <section className="mt-10"><h2 className="mb-3">Who has a plan</h2><div className="flex flex-wrap items-start gap-x-6"><Tabs label="Show" value={f.status} set={(status) => set({ ...f, status, page: 1 })} items={{ active: "Now", ended: "Ended" }} /><label><span className="sr-only">Plan</span><select className="field !min-h-9 !py-1" value={f.plan} onChange={(e) => set({ ...f, plan: e.target.value, page: 1 })}><option value="">Every plan</option>{plans.map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}</select></label></div>
    <View from={l}>{(d) => d.items.length ? <><Table head={["Member", "Plan", "Since", "Ends", "How", ...(bill && f.status === "active" ? [""] : [])]}>{d.items.map((s) => <tr key={s.id}><td className="font-semibold">{s.holder}</td><td>{s.plan}{s.founding_number && <> <Badge tone="gold">First member {s.founding_number}</Badge></>}</td><td className="whitespace-nowrap">{day(s.starts_at)}</td><td className="whitespace-nowrap">{s.ends_at ? day(s.ends_at) : "Open"}</td><td>{s.origin === "staff_grant" ? `Given by ${s.granted_by ?? "staff"}` : "Bought"}{s.note && <span className="block text-soft">{s.note}</span>}</td>{bill && f.status === "active" && <td>{s.price_minor !== 0 && <Act className="btn btn-line btn-small" run={async () => router.push(`/admin/invoices/${(await send("POST", `/admin/invoices/from-plan/${s.id}`)).id}`)}>Make invoice<span className="sr-only"> for {s.holder}</span></Act>}</td>}</tr>)}</Table><Pages d={d} go={(page) => set({ ...f, page })} /></> : <Empty title="Nobody here" />}</View></section>;
}
