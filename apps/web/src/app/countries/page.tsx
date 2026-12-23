import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { count, type Row } from "@afrivexis/shared";
import { Badge, Empty, PageHead } from "@afrivexis/ui/ui";
import { meta, need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Country figures", description: "Official growth, investment and jobs figures for African countries, each with its year and source.", alternates: { canonical: "/countries" } };
export default async function Countries() {
  const [rows, m] = await Promise.all([need<Row[]>("/growth/compare"), meta()]);
  const by = Map.groupBy(rows, (r) => r.code);
  return <div className="wrap py-8"><PageHead title="Country figures" intro="Official figures on growth, investment and jobs. The year can differ between countries." /><ul className="mb-8 flex flex-wrap gap-2">{m.countries.map((c: Row) => <li key={c.code}><Link className="btn btn-line" href={`/countries/${c.code}`}>{c.name}{c.status !== "active" && c.status !== "live" && <Badge>Coming later</Badge>}</Link></li>)}</ul>
    {by.size ? [...by.values()].map((g) => <section key={g[0].code} className="mb-8"><h2>{g[0].name}</h2><div className="relative overflow-x-auto" tabIndex={0}><table className="table mt-2"><thead><tr><th scope="col">Country</th><th scope="col">Figure</th><th scope="col">Year</th><th scope="col">Source</th></tr></thead><tbody>{g.map((r) => <tr key={r.country_code}><td>{r.country}</td><td className="tabular-nums">{count(Math.round(r.value * 10) / 10)} {r.unit}</td><td>{r.year}</td><td><a className="link" href={r.url}>{r.source}</a></td></tr>)}</tbody></table></div></section>) : <Empty title="Figures have not been loaded yet"><p>They come from the World Bank once the import is switched on.</p></Empty>}</div>;
}
