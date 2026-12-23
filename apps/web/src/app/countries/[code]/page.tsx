import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { CATEGORY, count, type Row } from "@afrivexis/shared";
import { Trend } from "@/components/trend";
import { Flag } from "@afrivexis/ui/flag";
import { Note, Out, PageHead } from "@afrivexis/ui/ui";
import { maybe, need } from "@afrivexis/ui/lib/server";
type P = { params: Promise<{ code: string }> };
const load = async (p: P["params"]) => need(`/growth/countries/${encodeURIComponent((await p).code)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const c = await load(params); return { title: `${c.name}: figures, sectors and official offices`, alternates: { canonical: `/countries/${c.code}` } }; }
export default async function Country({ params }: P) {
  const c = await load(params), sectors = await maybe<Row[]>(`/growth/sectors?country=${c.code}`, []);
  return <div className="wrap py-8"><PageHead back={{ href: "/countries", label: "Countries of Africa" }} title={c.name} intro={<span className="flex items-center gap-3"><Flag code={c.code} className="!h-9 !w-12" />{c.region}</span>}><Link className="btn btn-line" href={`/companies?country=${c.code}`}>Companies here</Link></PageHead>{c.coverage_note && <Note>{c.coverage_note}</Note>}
    <div className="mt-8 grid gap-10 lg:grid-cols-[1.3fr_1fr]"><section><h2 className="mb-4">The economy in official figures</h2>{c.figures.length ? <div className="space-y-8">{c.figures.map((s: Row) => <Trend key={s.code} s={s} />)}</div> : <p className="text-soft">Figures have not been loaded yet. They come from the World Bank once the import is switched on.</p>}</section>
      <div className="space-y-8"><section><h2>Open on Afrivexis now</h2>{c.open_opportunities.length ? <ul className="rows mt-2">{c.open_opportunities.map((o: Row) => <li key={o.category}><Link className="flex justify-between py-2.5 hover:underline" href={`/opportunities?country=${c.code}&category=${o.category}`}><span>{CATEGORY[o.category]}</span><span className="tabular-nums">{count(o.open)}</span></Link></li>)}</ul> : <p className="mt-2 text-soft">Nothing is open here yet. Join free and save a search, and we tell you when something opens.</p>}</section>
        <section><h2>By sector</h2><table className="table mt-2"><thead><tr><th scope="col">Sector</th><th scope="col">Listings</th><th scope="col">Companies</th></tr></thead><tbody>{sectors.map((s) => <tr key={s.id}><td><Link className="link" href={`/sectors/${s.code}`}>{s.name}</Link></td><td className="tabular-nums">{count(s.open_opportunities)}</td><td className="tabular-nums">{count(s.companies)}</td></tr>)}</tbody></table></section>
        {!!c.authorities.length && <section><h2>Official offices</h2><ul className="rows mt-2">{c.authorities.map((a: Row) => <li key={a.url} className="py-2.5"><Out href={a.url}>{a.name}</Out><p className="text-soft">{a.covers}</p></li>)}</ul></section>}</div></div></div>;
}
