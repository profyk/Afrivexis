import type { Metadata } from "next";
import Link from "../link";
import { AREA, plural, sectorIcon, type Row } from "@afrivexis/shared";
import { Tile } from "../icon";
import { PageHead } from "../ui";
import { maybe, meta, need } from "../lib/server";
export const metadata: Metadata = { title: "Industries", description: "Farming, water, health, aviation, shipping, mining, building and more. See the companies, tenders, funding and rules of each industry in Africa.", alternates: { canonical: "/sectors" } };
export default async function Sectors() {
  await need("/sectors/manufacturing");
  const [m, n] = await Promise.all([meta(), maybe<Row[]>("/growth/sectors", [])]), all: Row[] = m.sectors;
  // A featured part of an industry, such as aviation, gets a card of its own.
  const card = (s: Row) => { const x = n.find((y) => y.id === s.id), parts = all.filter((c) => c.parent_id === s.id && !c.featured); return <li key={s.id} className="card card-link"><div className="flex items-center gap-4"><Tile big icon={sectorIcon(s.code)} look={s.featured ? "gold" : "navy"} /><div><h3 className="text-[1.2rem]"><Link className="cover hover:underline" href={`/sectors/${s.code}`}>{s.name}</Link></h3>{x && <p className="text-soft">{plural(x.companies, "company", "companies")}, {plural(x.open_opportunities, "open listing")}</p>}</div></div>{s.intro && <p className="mt-3 max-w-2xl">{s.intro}</p>}{!!parts.length && <p className="mt-1 flex flex-wrap gap-x-4">{parts.map((c) => <Link key={c.id} className="link relative py-1" href={`/sectors/${c.code}`}>{c.name}</Link>)}</p>}</li>; };
  return <div className="wrap py-8"><PageHead title="Industries" intro="Choose yours. Each page brings together its companies, open work, funding, rules and warnings, and shows which other industries it needs." />
    <nav aria-label="Groups of industries"><ul className="mb-8 flex flex-wrap gap-2">{Object.entries(AREA).map(([k, v]) => <li key={k}><a className="btn btn-line btn-small" href={`#${k}`}>{v}</a></li>)}</ul></nav>
    {Object.entries(AREA).map(([k, v]) => <section key={k} id={k} className="mb-10 scroll-mt-24"><h2 className="mb-4">{v}</h2><ul className="grid gap-4 md:grid-cols-2">{all.filter((s) => s.area === k && !s.parent_id).flatMap((s) => [s, ...all.filter((c) => c.parent_id === s.id && c.featured)]).map(card)}</ul></section>)}</div>;
}
