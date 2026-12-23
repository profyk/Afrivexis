import type { Metadata } from "next";
import { figure, GAP_KIND, plural, sides, type Row } from "@afrivexis/shared";
import { KeepIdea } from "@/components/keep-idea";
import { Compare, GapCard, NoPromise, Source } from "@afrivexis/ui/gaps";
import { Icon } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";
import { maybe, meta, need } from "@afrivexis/ui/lib/server";
import { Sums } from "@afrivexis/ui/sums";
import { Badge, Note, Out, PageHead } from "@afrivexis/ui/ui";

type P = { params: Promise<{ slug: string }> };
const load = async (params: P["params"]) => need(`/gaps/${encodeURIComponent((await params).slug)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const g = await load(params); return { title: g.title, description: g.summary, alternates: { canonical: `/gaps/${g.slug}` } }; }
export default async function Gap({ params }: P) {
  const g = await load(params), [m, near] = await Promise.all([meta(), maybe<Row[]>(`/gaps?sector=${g.industry_code}`, [])]);
  const { pairs, single } = sides(g.figures), others = near.filter((x) => x.slug !== g.slug).slice(0, 3), list = (items: string[]) => <ul className="mt-3 space-y-2">{items.map((x) => <li key={x} className="tick"><Icon name="checkmark-outline" className="size-5" />{x}</li>)}</ul>;
  const doors: [string, string, boolean][] = [[`/companies?sector_id=${g.sector_id}`, g.found.companies ? `${plural(g.found.companies, "company", "companies")} in ${g.sector.toLowerCase()}, to learn from or buy from` : "Companies, to learn from or buy from", m.features.companies], [`/opportunities?category=procurement&sector_id=${g.sector_id}`, g.found.tenders ? `${plural(g.found.tenders, "open tender")} in ${g.sector.toLowerCase()}` : "Tenders, to see who buys", m.features.opportunities !== false], ["/opportunities?category=funding", g.found.funding ? `${plural(g.found.funding, "open grant or fund", "open grants and funds")}` : "Grants and funding", m.features.opportunities !== false], ["/trade", "Selling to other African countries", m.features.trade_rules], [`/sectors/${g.industry_code}`, `All about ${g.industry.toLowerCase()}`, m.features.sector_pages]];
  return <div className="wrap py-8"><PageHead back={{ href: "/gaps", label: "All gaps" }} title={g.title} intro={g.summary}><Badge tone="gold">{GAP_KIND[g.kind]}</Badge></PageHead>
    <div className="grid gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,1fr)_21rem]"><div className="space-y-12">
      <section><h2>The gap in figures</h2><p className="mt-1 text-soft">{g.country_code ? `For ${m.countries.find((c: Row) => c.code === g.country_code)?.name ?? "one country"}` : "For Africa as a whole"}.</p><div className="mt-5 space-y-8">{pairs.map((p) => <div key={p[0].label}><Compare pair={p} /><div className="mt-2"><Source f={p[0]} /></div></div>)}{single.map((f) => <div key={f.label}><p className="font-head text-[1.5rem] font-semibold leading-tight">{figure(f)}</p><p>{f.label}</p>{f.detail && <p className="text-soft">{f.detail}</p>}<Source f={f} /></div>)}</div></section>
      <div className="grid gap-10 sm:grid-cols-2"><section><h2>What you could make or do</h2>{list(g.make)}</section><section><h2>Jobs this needs</h2>{list(g.jobs)}</section></div>
      <section><h2>How to start small</h2><ol className="mt-4 space-y-4">{g.steps.map((x: string, i: number) => <li key={x} className="flex gap-4"><span aria-hidden className="font-head flex size-9 shrink-0 items-center justify-center rounded-full bg-sky font-semibold text-head">{i + 1}</span><span className="pt-1">{x}</span></li>)}</ol></section>
      <Note tone="warn" title="Be careful">{g.watch_out}</Note>
      {!!g.rules.length && <section><h2>Rules and papers</h2><ul className="rows mt-2">{g.rules.map((f: Row) => <li key={f.label} className="py-4"><h3>{f.label}</h3><p className="mt-1">{f.detail}</p><Source f={f} /></li>)}</ul></section>}
    </div><aside className="space-y-8"><KeepIdea slug={g.slug} />
      {!!g.helps.length && <section><h2 className="text-[1.2rem]">Money to start with</h2><ul className="rows mt-1">{g.helps.map((f: Row) => <li key={f.label} className="py-3.5"><h3>{f.label}</h3><p>{f.detail}</p><Source f={f} /></li>)}</ul></section>}
      <section><h2 className="text-[1.2rem]">On Afrivexis</h2><ul className="mt-2 space-y-1">{doors.filter(([, , on]) => on).map(([href, l]) => <li key={href}><Link className="link inline-block py-1.5" href={href}>{l}</Link></li>)}<li><Link className="link inline-block py-1.5" href="/money">Learn money skills first</Link></li></ul></section>
      {g.country_code === "ZA" && <p className="text-[.95rem] text-soft">Ready to register? See the <Link className="link" href="/guides">country guides</Link>, or go straight to <Out href="https://www.bizportal.gov.za/">BizPortal</Out>, the official site.</p>}</aside></div>
    <div className="mt-12"><Sums /></div><div className="mt-6"><NoPromise /></div>
    {!!others.length && <section className="mt-12"><h2>More gaps in {g.industry.toLowerCase()}</h2><ul className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">{others.map((x) => <GapCard key={x.id} g={x} level={3} />)}</ul></section>}</div>;
}
