import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import type { PageOf, Row } from "@afrivexis/shared";
import { Tile } from "@afrivexis/ui/icon";
import { LessonRow } from "@afrivexis/ui/lists";
import { PageHead } from "@afrivexis/ui/ui";
import { maybe, meta, NONE } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Start here", description: "Never started a business? Begin with short, plain lessons on money, papers and finding your first customers.", alternates: { canonical: "/start" } };
export default async function Start() {
  const [l, m] = await Promise.all([maybe<PageOf>("/content?kind=lesson&size=100", NONE), meta()]);
  const living = l.items.filter((x) => x.topic === "living"), business = l.items.filter((x) => ["start", "compliance", "money", "growth", "tenders"].includes(x.topic));
  const list = (items: Row[]) => <ol className="mt-4 -ml-3">{items.map((x, i) => <LessonRow key={x.id} l={x} n={i + 1} />)}</ol>;
  return <div className="wrap py-8"><PageHead title="Start here" intro="You do not need money, a company or experience to begin. Pick the path that fits you today. Every lesson is free." />
    <div className="grid gap-6 lg:grid-cols-2"><section className="card"><Tile big icon="cash-outline" look="green" /><h2 className="mt-4">Make life at home steadier</h2><p className="mt-1 text-soft">Money, debt, papers and skills.</p>{list(living)}</section><section className="card"><Tile big icon="storefront-outline" look="gold" /><h2 className="mt-4">Start and grow a business</h2><p className="mt-1 text-soft">From an idea to your first customers, records and funding.</p>{list(business)}</section></div>
    <section className="on-navy mt-10 rounded-[10px] bg-navy p-6 text-white md:p-9"><h2>When you are ready for the next step</h2><ul className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-4">{[...(m.features.gaps ? [["/gaps", "Gaps to fill", "What we buy from far away and could make here."]] : []), ["/opportunities?group=first_business", "Funding for first businesses", "Grants and support set aside for new owners."], ["/opportunities?category=work", "Paid work and learnerships", "Earn while you learn."], ...(m.features.impact ? [["/impact", "Your step-by-step plan", "Tick off each step and keep your notes."]] : [])].map(([h, t, d]) => <li key={h}><Link className="font-semibold text-gold underline underline-offset-4" href={h}>{t}</Link><p className="mt-1">{d}</p></li>)}</ul></section></div>;
}
