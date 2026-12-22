import type { Metadata } from "next";
import Link from "next/link";
import { money, type Row } from "@afrivexis/shared";
import { Badge, Note, PageHead } from "@/components/ui";
import { meta, need } from "@/lib/server";
export const metadata: Metadata = { title: "Plans", description: "Searching, learning and applying are free. Teams can choose a plan with more places.", alternates: { canonical: "/pricing" } };
export default async function Pricing() {
  const [l, m] = await Promise.all([need<Row[]>("/meta/plans"), meta()]);
  return <div className="wrap py-8"><PageHead title="Plans" intro="Searching, learning and alerts are free for everyone. Plans add room for teams." />{!m.features.billing && <div className="mb-6"><Note title="Paid plans are not on sale yet">Prices marked as a guide may change. Nobody is charged today.</Note></div>}
    <div className="overflow-x-auto"><table className="table"><thead><tr><th scope="col">Plan</th><th scope="col">Price</th><th scope="col">What you get</th></tr></thead><tbody>{l.map((p) => <tr key={p.code}><th scope="row" className="!whitespace-normal !text-ink"><span className="font-head text-[1.1rem]">{p.name}</span><span className="block font-normal text-soft">{p.description}</span></th><td className="whitespace-nowrap">{p.price_minor === null ? "On request" : p.price_minor === 0 ? "Free" : `${money(p.price_minor / 100, p.currency)} a ${p.billing_interval ?? "month"}`} {p.indicative && <Badge tone="warn">Guide only</Badge>}</td><td><ul>{p.entitlements.map((e: Row) => <li key={e.key}>{e.label}: {e.value === 1 && /access/.test(e.key) ? "included" : e.value}</li>)}</ul></td></tr>)}</tbody></table></div>
    <p className="mt-6">Paying never changes search results or verification. <Link className="link" href="/contact?topic=partnership">Ask about a plan for your institution</Link>.</p></div>;
}
