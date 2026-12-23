import type { Metadata } from "next";
import Link from "@/components/link";
import { plural, sectorIcon, type Row } from "@afrivexis/shared";
import { Tile } from "@/components/icon";
import { PageHead } from "@/components/ui";
import { maybe, meta, need } from "@/lib/server";
export const metadata: Metadata = { title: "Sectors", description: "Manufacturing, logistics, agriculture, mining, property and more. See the companies and open work in each sector.", alternates: { canonical: "/sectors" } };
export default async function Sectors() {
  await need("/sectors/manufacturing");
  const [m, n] = await Promise.all([meta(), maybe<Row[]>("/growth/sectors", [])]);
  return <div className="wrap py-8"><PageHead title="Sectors" intro="Each sector has its own page, with the details that buyers in that sector ask for." />
    <ul className="grid gap-4 md:grid-cols-2">{m.sectors.filter((s: Row) => !s.parent_id).map((s: Row) => { const x = n.find((y) => y.id === s.id); return <li key={s.id} className="card card-link"><div className="flex items-center gap-4"><Tile big icon={sectorIcon(s.code)} look={s.featured ? "gold" : "navy"} /><div><h2 className="text-[1.2rem]"><Link className="cover hover:underline" href={`/sectors/${s.code}`}>{s.name}</Link></h2>{x && <p className="text-soft">{plural(x.companies, "company", "companies")}, {plural(x.open_opportunities, "open listing")}</p>}</div></div><div className="mt-3">{s.intro && <p className="max-w-2xl">{s.intro}</p>}<p className="mt-1 flex flex-wrap gap-x-4">{m.sectors.filter((c: Row) => c.parent_id === s.id).map((c: Row) => <Link key={c.id} className="link py-1" href={`/sectors/${c.code}`}>{c.name}</Link>)}</p></div></li>; })}</ul></div>;
}
