import { Flag } from "@afrivexis/ui/flag";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { day } from "@afrivexis/shared";
import { guide } from "@afrivexis/ui/lib/minerals";
import Link from "@afrivexis/ui/link";
import { land, MINERAL_KIND, picture } from "@afrivexis/ui/minerals";
import { Share } from "@afrivexis/ui/report";
import { Badge, Note, Out, PageHead } from "@afrivexis/ui/ui";

type P = { params: Promise<{ slug: string }> };
const load = async (p: P["params"]) => { const { slug } = await p; return (await guide()).minerals.find((m) => m.slug === slug) ?? notFound(); };
export async function generateMetadata({ params }: P): Promise<Metadata> { const m = await load(params); return { title: `${m.name} in Africa`, description: `${m.looks.slice(0, 140)}`, alternates: { canonical: `/minerals/${m.slug}` } }; }
/** What a finder must know before anything else. */
const FIRST: Record<string, [string, string]> = {
  precious: ["Leave it where it is", "Raw gold and platinum may not be kept, carried or sold without a licence in South Africa. Other countries have rules of their own."],
  diamond: ["Hand it in", "In South Africa a person who finds a rough diamond must take it to the nearest police station as soon as possible. Never sell it to a stranger."],
  gem: ["Take a photo and leave it", "Digging for stones to sell needs a licence, also on your own land."],
  ore: ["Take a photo and leave it", "Digging needs a licence, also on your own land."],
  radioactive: ["Do not touch it and do not take it home", "It gives off radiation, and its dust is dangerous to breathe. Move away and tell the mining department."],
  asbestos: ["Do not touch it and do not break it", "Its fibres cause cancer years later. Move away against the wind, and tell your municipality."],
  heritage: ["Do not move it", "In South Africa it belongs to the nation. The place where it lies tells scientists as much as the stone itself."],
};
export default async function OneMineral({ params }: P) {
  const m = await load(params), danger = m.find === "radioactive" || m.find === "asbestos", [head, text] = FIRST[m.find];
  const First = <Note tone={danger ? "bad" : "warn"} title={`Did you find it? ${head}`}><p>{text}</p><p className="mt-2"><Link className="link" href="/minerals/found">Read what to do, step by step</Link></p></Note>;
  return <article className="wrap py-8"><PageHead back={{ href: "/minerals", label: "Africa’s minerals" }} title={m.name} intro={m.also || undefined}><Badge tone={m.kind === "care" ? "warn" : "info"}>{MINERAL_KIND[m.kind]}</Badge></PageHead>
    <div className="grid gap-8 lg:grid-cols-[1.4fr_1fr]"><div className="min-w-0 space-y-8">{danger && First}
      {!!m.pictures.length && <div className={`skip-low grid gap-4 ${m.pictures.length > 1 ? "sm:grid-cols-2" : ""}`}>{m.pictures.map((p) => <figure key={p.file}><img src={picture(p.file)} alt={p.alt} width={800} height={600} className="aspect-[4/3] w-full rounded-[14px] bg-mist object-cover" /><figcaption className="mt-1.5 text-[.925rem] text-soft">This piece: {p.from}. <Out href={p.url}>Smithsonian museum</Out></figcaption></figure>)}</div>}
      <section><h2>What it looks like</h2><p className="mt-2 max-w-[42rem]">{m.looks}</p></section>
      <section><h2>How to tell</h2><p className="mt-2 max-w-[42rem]">{m.tell}</p><p className="mt-2 max-w-[42rem] text-soft">Eyes can be wrong. Only a laboratory can say for sure what a stone is.</p></section>
      <section><h2>How it is mined</h2><p className="mt-2 max-w-[42rem]">{m.mined}</p><p className="mt-2"><Link className="link" href="/learn/how-mining-works">How mining works, step by step</Link></p></section>
      {m.careful && <Note tone="warn" title="Be careful">{m.careful}</Note>}</div>
      <div className="space-y-8"><section className="rounded-[14px] bg-mist p-5"><h2>What it is used for</h2><ul className="mt-2 list-disc space-y-1 pl-5">{m.uses.map((u) => <li key={u}>{u}</li>)}</ul></section>{!danger && First}
        <section><h2>Where in Africa</h2><ul className="rows mt-2">{m.places.map((p) => <li key={p.country_code} className="py-3"><p className="flex items-center gap-2 font-semibold"><Flag code={p.country_code} /><Link className="hover:underline" href={`/minerals?country=${p.country_code}`}>{land(p.country_code)}</Link></p><p>{p.place}</p>{p.note && <p className="text-soft">{p.note}</p>}<p className="text-[.925rem]"><Out href={p.source_url}>Source<span className="sr-only"> for {land(p.country_code)}</span></Out></p></li>)}</ul></section></div></div>
    <div className="mt-10 border-t border-line pt-5">{!!m.sources.length && <p>More to read: {m.sources.map((s, i) => <span key={s.url}>{i > 0 && ", "}<Out href={s.url}>{s.title}</Out></span>)}</p>}<p className="mt-1 text-soft">Last checked on {day(m.checked_on)}. Mines open and close, so ask before you travel. Amounts for 2025 are estimates of the U.S. Geological Survey.</p><p className="mt-4 flex flex-wrap gap-5"><Share title={`${m.name} in Africa`} /></p></div></article>;
}
