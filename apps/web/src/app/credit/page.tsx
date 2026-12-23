import type { Metadata } from "next";
import { day, type PageOf, type Row } from "@afrivexis/shared";
import { FarmRule } from "@afrivexis/ui/farming";
import { CONNECTED } from "@afrivexis/ui/lib/env";
import { guide } from "@afrivexis/ui/lib/minerals";
import { maybe, meta, NONE } from "@afrivexis/ui/lib/server";
import Link from "@afrivexis/ui/link";
import { land } from "@afrivexis/ui/minerals";
import { Badge, Empty, Note, Out, PageHead } from "@afrivexis/ui/ui";
import { notFound } from "next/navigation";
import { KIND } from "../../components/credit-words";

export const metadata: Metadata = { title: "Get the credit you deserve", description: "Did you find a mineral, invent something or keep old knowledge alive? Date it, keep the proof, and be named for it.", alternates: { canonical: "/credit" } };
const STEPS = [
  ["Write it in your own words", "What you found or made, when, and who helped you. Add photos. Only you see it until you send it."],
  ["Get your dated proof", "We give your report a reference and a fingerprint, a code that fits only your exact words. If one letter changes, the code no longer fits."],
  ["Hear from us", "A person reads it and tells you which office, university or patent adviser can help you next."],
  ["Be named, if you want", "You can ask for public credit. You write the text, we check what we can, and you can take it down at any time."],
];
/** True stories, each with its source. Afrivexis had no part in them. */
const TRUE = [
  { name: "Jumanne Ngoma", place: "Tanzania", text: "Found the blue stone that the world calls tanzanite, in January 1967. In 2018, half a century later, the president thanked him as a hero who had long been forgotten, and gave him 100 million shillings.", source: "The Citizen", url: "https://www.thecitizen.co.tz/tanzania/news/national/magufuli-issues-sh100-million-to-discoverer-of-tanzanite-2629982" },
  { name: "Edmond Albius", place: "Réunion", text: "Was a boy of 12 and enslaved when he worked out how to pollinate vanilla flowers by hand. Growers still use his method. He died poor, and others tried to take the credit.", source: "Europeana", url: "https://www.europeana.eu/stories/edmond-albius" },
  { name: "The San and the Khoi", place: "South Africa", text: "Knew rooibos long before it was sold in shops. Now the industry pays a share for that knowledge: R12.2 million was paid in July 2022.", source: "South African Government", url: "https://www.gov.za/news/media-statements/foresty-fisheries-and-environment-payment-benefits-rooibos-san-and-khoi" },
  { name: "The miners of Ngwenya", place: "Eswatini", text: "Dug red ochre at Lion Cavern more than 40,000 years ago. It is the oldest known mine in the world.", source: "UNESCO", url: "https://whc.unesco.org/en/tentativelists/5421" },
];
export default async function Credit() {
  const [g, m, wall] = await Promise.all([guide(), meta(), maybe<PageOf>("/credit?size=12", NONE)]);
  if (CONNECTED && !m.features.credit) notFound();
  const rules = g.rules.filter((r) => r.topic === "invention");
  return <div className="wrap py-8"><PageHead title="Get the credit you deserve" intro="Africans find, invent and know a great deal that the world uses without saying their names. Write yours down, with a date, before somebody else does.">{CONNECTED && <><Link className="btn btn-line" href="/credit/mine">My reports</Link><Link className="btn btn-main" href="/credit/new">Write my report</Link></>}</PageHead>
    {!CONNECTED && <div className="mb-8 max-w-[52rem]"><Note title="Sending a report opens soon">It needs accounts, which are not switched on yet. Until then, write down what you found or made, with the date and photos, and ask somebody you trust to sign it. Keep an invention secret.</Note></div>}
    <ol className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">{STEPS.map(([t, x], i) => <li key={t} className="card"><span aria-hidden="true" className="font-head flex size-11 items-center justify-center rounded-full bg-gold text-[1.1rem] font-semibold text-on-gold">{i + 1}</span><h2 className="mt-3 !text-[1.1rem]">{t}</h2><p className="mt-1 text-soft">{x}</p></li>)}</ol>
    <div className="mt-8 grid gap-4 md:grid-cols-2"><Note tone="good" title="What the proof shows">That Afrivexis received exactly these words and photos from you, at this date and time.</Note><Note tone="warn" title="What it does not show">It is not a patent, a licence or a right to a mineral, and it does not prove that you were the first. We never promise money.</Note></div>
    <section className="mt-12"><h2>People we name</h2>{wall.items.length ? <ul className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">{wall.items.map((h: Row) => <li key={h.slug} className="card card-link"><Badge tone="gold">{KIND[h.kind]}</Badge><h3 className="mt-2"><Link className="cover" href={`/credit/people/${h.slug}`}>{h.title}</Link></h3><p className="font-medium">{h.name}</p><p className="text-soft">{land(h.country_code)}, {day(h.shown_at)}</p></li>)}</ul> : <div className="mt-4"><Empty title="Nobody yet. You can be the first."><p>We show only real people who asked for it.</p></Empty></div>}</section>
    <section className="mt-12"><h2>Why a name and a date matter</h2><p className="mt-1 text-soft">True stories from history.</p><ul className="mt-4 grid gap-4 md:grid-cols-2">{TRUE.map((s) => <li key={s.name} className="card"><h3>{s.name}</h3><p className="text-[.925rem] font-semibold text-bronze">{s.place}</p><p className="mt-1">{s.text}</p><p className="mt-2 text-[.95rem]"><Out href={s.url}>{s.source}</Out></p></li>)}</ul></section>
    {!!rules.length && <section className="mt-12 max-w-[52rem]"><h2>Did you invent something? Read this first</h2><ul className="rows mt-2">{rules.map((r) => <FarmRule key={r.code} r={r} />)}</ul></section>}
    <p className="mt-10 flex flex-wrap gap-5"><Link className="link" href="/minerals/found">I found a stone or a mineral</Link>{CONNECTED && <Link className="link" href="/credit/check">Check a proof</Link>}</p></div>;
}
