import type { Metadata } from "next";
import Link from "../link";
import { count, day, sectorIcon, type Row } from "@afrivexis/shared";
import { Tile } from "../icon";
import { CompanyRow, OppRow } from "../lists";
import { Empty, PageHead } from "../ui";
import { meta, need } from "../lib/server";
type P = { params: Promise<{ code: string }> };
export async function generateMetadata({ params }: P): Promise<Metadata> { const s = await need(`/sectors/${encodeURIComponent((await params).code)}`); return { title: `${s.name} in Africa`, description: s.intro ?? `Companies and open work in ${s.name.toLowerCase()}.`, alternates: { canonical: `/sectors/${s.code}` } }; }
export default async function Sector({ params }: P) {
  const [s, m] = await Promise.all([need(`/sectors/${encodeURIComponent((await params).code)}`), meta()]);
  return <div className="wrap py-8"><div className="mb-3"><Tile big icon={sectorIcon(s.code)} look="gold" /></div><PageHead back={{ href: "/sectors", label: "All sectors" }} title={s.name} intro={s.intro}><Link className="btn btn-main" href={`/companies?sector_id=${s.id}`}>Find a company</Link>{s.code === "logistics" && m.features.transport && <Link className="btn btn-line" href="/transport">Find transport</Link>}{s.code === "agriculture" && m.features.farming && <Link className="btn btn-line" href="/farmers">Buy from farmers</Link>}{m.features.rfqs && <Link className="btn btn-line" href="/orgs">Ask for quotations</Link>}</PageHead>
    {!!s.parts.length && <ul className="mb-8 flex flex-wrap gap-2">{s.parts.map((p: Row) => <li key={p.id}><Link className="btn btn-line btn-small" href={`/sectors/${p.code}`}>{p.name} ({count(p.companies)})</Link></li>)}</ul>}
    {s.code === "mining" && m.features.minerals && <p className="mb-8 flex flex-wrap gap-2"><Link className="btn btn-line" href="/minerals">Africa’s minerals</Link><Link className="btn btn-line" href="/learn/start-a-mining-company">Start a legal mining company</Link><Link className="btn btn-line" href="/learn/illegal-mining">The cost of illegal mining</Link></p>}
    <div className="grid gap-10 lg:grid-cols-2"><section><h2 className="mb-4">Companies</h2>{s.companies.items.length ? <><ul className="rows">{s.companies.items.map((c: Row) => <CompanyRow key={c.id} c={c} regions={m.regions} />)}</ul>{s.companies.total > s.companies.items.length && <Link className="link mt-4 inline-block" href={`/companies?sector_id=${s.id}`}>See all {count(s.companies.total)}</Link>}</> : <Empty title="No companies here yet"><p><Link className="link" href="/sign-up">Be the first to add yours</Link></p></Empty>}</section>
      <section><h2 className="mb-4">Open listings</h2>{s.opportunities.items.length ? <><ul className="rows">{s.opportunities.items.map((o: Row) => <OppRow key={o.id} o={o} regions={m.regions} />)}</ul><Link className="link mt-4 inline-block" href={`/opportunities?sector_id=${s.id}`}>See all {count(s.opportunities.total)}</Link></> : <Empty title="No open listings in this sector today" />}</section></div>
    {!!s.requests.length && <section className="mt-10"><h2>Companies asking for quotations</h2><ul className="rows mt-3">{s.requests.map((r: Row) => <li key={r.id} className="py-3"><Link className="font-semibold hover:underline" href={`/rfqs/${r.id}`}>{r.title}</Link><p className="text-soft">Closes {day(r.closes_at)}. Sign in to answer.</p></li>)}</ul></section>}
    {!!s.fields.length && <section className="mt-10 rounded-[10px] bg-mist p-5"><h2>What companies in this sector can show</h2><p className="mt-2">{s.fields.map((f: Row) => f.label).join(", ")}.</p><Link className="link mt-3 inline-block" href="/orgs/new">Add your company</Link></section>}
    {!!s.guides.length && <section className="mt-10"><h2>Read more</h2><ul className="mt-2">{s.guides.map((g: Row) => <li key={g.id}><Link className="link" href={`/${g.kind === "lesson" ? "learn" : g.kind === "report" ? "reports" : "guides"}/${g.slug}`}>{g.title}</Link></li>)}</ul></section>}
  </div>;
}
