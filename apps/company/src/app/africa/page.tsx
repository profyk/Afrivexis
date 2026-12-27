import type { Metadata } from "next";
import type { Row } from "@afrivexis/shared";
import { Nations } from "@afrivexis/ui/flag";
import { meta, need, site } from "@afrivexis/ui/lib/server";
import Link from "@afrivexis/ui/link";
import { PageHead } from "@afrivexis/ui/ui";

export const metadata: Metadata = { title: "Where we work", description: "The African countries where people and businesses can join Afrivexis, and where our own local work has started.", alternates: { canonical: "/africa" } };

export default async function Africa() {
  await need("/meta");
  const [{ countries }, { fields: f }] = await Promise.all([meta(), site()]);
  const open: Row[] = countries.filter((c: Row) => c.status === "active");
  const regions = [...Map.groupBy(countries as Row[], (c) => c.region as string)].sort(([a], [b]) => a.localeCompare(b));
  return <div className="wrap py-8">
    <PageHead title="Where we work" intro={f["corporate.market"]}><Link className="btn btn-main" href="/countries">Country figures</Link></PageHead>
    {!!open.length && <section><h2>Local sources and guides</h2><p className="mb-4 mt-2 max-w-2xl">We collect official notices and write guides here.</p><Nations codes={open.map((c) => c.code)} /></section>}
    <section className="mt-12"><h2>Open to join</h2><p className="mt-2 max-w-2xl">People and businesses in these countries can open an account. Local sources follow country by country, after we have read the law there.</p>
      <div className="mt-6 grid gap-8 md:grid-cols-2">{regions.map(([region, list]) => <div key={region}><h3 className="mb-3 text-[1.1rem]">{region}</h3><Nations codes={list.filter((c) => c.status !== "paused").map((c) => c.code)} /></div>)}</div>
    </section>
    <p className="mt-10 flex flex-wrap gap-5"><Link className="link" href="/offices">Our offices</Link><Link className="link" href="/partners">Partners</Link></p>
  </div>;
}
