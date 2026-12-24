import type { Metadata } from "next";
import { day, opts } from "@afrivexis/shared";
import { Filters, Pick, PickCountry } from "@afrivexis/ui/filters";
import { guide } from "@afrivexis/ui/lib/minerals";
import Link from "@afrivexis/ui/link";
import { Found } from "@afrivexis/ui/lists";
import { land, MINERAL_KIND, MineralCard } from "@afrivexis/ui/minerals";
import { Empty, PageHead } from "@afrivexis/ui/ui";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "Africa’s minerals", description: "What each mineral looks like, where in Africa it is found, what it is used for and what to do when you find one.", alternates: { canonical: "/minerals" } };
export default async function Minerals({ searchParams }: P) {
  const p = await searchParams, g = await guide(), words = (p.q ?? "").toLowerCase().split(/\s+/).filter(Boolean);
  const countries = [...new Set(g.minerals.flatMap((m) => m.places.map((x) => x.country_code)))].map((c) => ({ value: c, label: land(c) })).sort((a, b) => a.label.localeCompare(b.label));
  const list = g.minerals.filter((m) => {
    const text = [m.name, m.also, m.looks, m.tell, MINERAL_KIND[m.kind], ...m.uses, ...m.places.flatMap((x) => [x.place, land(x.country_code)])].join(" ").toLowerCase();
    return (!p.country || m.places.some((x) => x.country_code === p.country)) && (!p.kind || m.kind === p.kind) && words.every((w) => text.includes(w));
  });
  return <div className="wrap py-8"><PageHead title="Africa’s minerals" intro="Know what is under your feet. See what each mineral looks like, where it is found and what the world makes from it."><Link className="btn btn-line" href="/learn/how-mining-works">How mining works</Link><Link className="btn btn-line" href="/minerals/found">I found something</Link></PageHead>
    <div className="finder"><Filters action="/minerals" search={{ value: p.q, label: "Name, colour or use" }} active={!!(p.country || p.kind)}><PickCountry name="country" label="Country" value={p.country} options={countries} /><Pick name="kind" label="Kind" value={p.kind} options={opts(MINERAL_KIND)} /></Filters>
      <div className="min-w-0"><Found n={list.length} what={["mineral", "minerals"]} />
        {list.length ? <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{list.map((m) => <MineralCard key={m.slug} m={m} country={p.country} />)}</ul> : <Empty title="Nothing matches"><p>Try one word, such as “green” or “battery”, or <Link className="link" href="/minerals">see every mineral</Link>.</p></Empty>}
        <p className="mt-8 max-w-[42rem] text-soft">We name the best-known places, not all of them. Mines open and close, and a country that is missing here can still have the mineral. Last checked on {day(g.checked_on)}. Photos: Smithsonian National Museum of Natural History, free for everybody to use.</p></div></div>
    <section className="mt-12 grid gap-4 md:grid-cols-3">{[["Mining without a licence", "What it does to the people underground, their families and the water.", "/learn/illegal-mining"], ["Start a legal mining company", "The steps from an idea to a licence.", "/learn/start-a-mining-company"], ["Get credit for your find or invention", "Date it, keep the proof, and be named.", "/credit"]].map(([t, x, to]) => <div key={to} className="card card-link"><h2 className="!text-[1.15rem]"><Link className="cover" href={to}>{t}</Link></h2><p className="mt-1 text-soft">{x}</p></div>)}</section></div>;
}
