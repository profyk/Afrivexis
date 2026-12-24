import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { count, type Row } from "@afrivexis/shared";
import { Flag, Nation } from "@afrivexis/ui/flag";
import { Empty, PageHead } from "@afrivexis/ui/ui";
import { meta, need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Countries of Africa", description: "Every African country, with official growth, investment and jobs figures, each with its year and source.", alternates: { canonical: "/countries" } };
export default async function Countries() {
  const [rows, m] = await Promise.all([need<Row[]>("/growth/compare"), meta()]);
  const by = Map.groupBy(rows, (r) => r.code);
  return <div className="wrap py-8"><PageHead title="Countries of Africa" intro="People and businesses in every African country can join. Open a country for its official figures, sectors and what is open now."><Link className="btn btn-main" href="/sign-up">Join free</Link></PageHead>
    <div className="mb-12 space-y-8">{[...Map.groupBy(m.countries as Row[], (c) => c.region)].sort(([a], [b]) => a.localeCompare(b)).map(([region, list]) => <section key={region}><h2 className="text-[1.2rem]">{region}</h2><ul className="mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{list.map((c) => <li key={c.code}><Link className="flex min-h-12 items-center gap-3 rounded-[10px] border border-line bg-surface px-3.5 py-2 font-medium hover:border-gold hover:bg-sky" href={`/countries/${c.code}`}><Flag code={c.code} />{c.name}</Link></li>)}</ul></section>)}</div>
    <h2 className="mb-1">Compare the figures</h2><p className="mb-6 text-soft">Official figures on growth, investment and jobs. The year can differ between countries.</p>
    {by.size ? [...by.values()].map((g) => <section key={g[0].code} className="mb-8"><h3>{g[0].name}</h3><div className="relative overflow-x-auto" tabIndex={0}><table className="table mt-2"><thead><tr><th scope="col">Country</th><th scope="col">Figure</th><th scope="col">Year</th><th scope="col">Source</th></tr></thead><tbody>{[...g].sort((a, b) => a.country.localeCompare(b.country)).map((r) => <tr key={r.country_code}><td><Nation code={r.country_code}>{r.country}</Nation></td><td className="tabular-nums">{count(Math.round(r.value * 10) / 10)} {r.unit}</td><td>{r.year}</td><td><a className="link" href={r.url}>{r.source}</a></td></tr>)}</tbody></table></div></section>) : <Empty title="Figures have not been loaded yet"><p>They come from the World Bank once the import is switched on.</p></Empty>}</div>;
}
