import type { Metadata } from "next";
import Link from "next/link";
import { count, daysLeft, type PageOf, type Row } from "@afrivexis/shared";
import { CATEGORY } from "@/components/lists";
import { SITE } from "@/lib/env";
import { maybe, meta, NONE, site, words } from "@/lib/server";

export const metadata: Metadata = { alternates: { canonical: "/" } };
export default async function Home() {
  const [s, m, { t }, soon, growth] = await Promise.all([site(), meta(), words(), maybe<PageOf>("/opportunities?sort=closing&size=6", NONE), maybe<Row>("/growth/countries/ZA", { open_opportunities: [] })]);
  const f = s.fields, open: Row = Object.fromEntries(growth.open_opportunities.map((x: Row) => [x.category, x.open]));
  const sectors = m.sectors.filter((x: Row) => x.featured && !x.parent_id);
  return <>
    <section className="on-navy bg-navy text-white"><div className="wrap grid gap-10 py-12 lg:grid-cols-[1.1fr_.9fr] lg:py-16">
      <div><h1 className="max-w-xl text-white">{f["home.title"]}</h1><p className="mt-4 max-w-xl text-[1.1rem] text-[#dbe4f5]">{f["home.intro"]}</p>
        <form action="/opportunities" role="search" className="mt-7 flex max-w-xl gap-2 rounded-[10px] bg-white p-2"><label htmlFor="q" className="sr-only">{t("home.search")}</label><input id="q" name="q" type="search" placeholder={t("home.search")} className="w-0 min-w-0 grow rounded-[8px] px-3 text-ink placeholder:text-soft" /><button className="btn btn-gold">{t("act.search")}</button></form>
        <p className="mt-5"><Link href="/start" className="font-semibold text-gold underline underline-offset-4">{t("home.new")}</Link></p></div>
      <nav aria-label="Kinds of opportunity" className="self-end"><ul className="divide-y divide-white/20 border-y border-white/20">{Object.entries(CATEGORY).map(([k, l]) => <li key={k}><Link href={`/opportunities?category=${k}`} className="flex items-baseline justify-between gap-4 py-2.5 hover:text-gold"><span className="font-medium">{l}</span><span className="tabular-nums text-[#dbe4f5]">{count(open[k] ?? 0)} open</span></Link></li>)}</ul></nav>
    </div></section>

    <section className="wrap grid gap-10 py-12 lg:grid-cols-[1.4fr_1fr]"><div>
      <div className="flex items-baseline justify-between gap-4"><h2>Closing soon</h2><Link className="link" href="/opportunities">See all open listings</Link></div>
      {soon.items.length ? <ul className="rows mt-4">{soon.items.map((o) => { const d = daysLeft(o.closes_at); return <li key={o.id}><Link href={`/opportunities/${o.id}`} className="grid grid-cols-[6.5rem_1fr] gap-4 py-3 hover:bg-mist"><span className={`font-head whitespace-nowrap font-semibold tabular-nums ${d?.soon ? "text-warn" : "text-navy"}`}>{d?.text.replace("Closes in ", "") ?? "Open"}</span><span><span className="block font-semibold">{o.title}</span><span className="text-soft">{o.buyer_name}</span></span></Link></li>; })}</ul> : <p className="mt-4 text-soft">No open listings yet. New ones appear here as soon as they are checked.</p>}
    </div>
    <div><h2>Who it is for</h2><ul className="rows mt-4">{(f["home.audiences"] ?? []).map((a: Row) => <li key={a.url}><Link href={a.url} className="block py-3 hover:bg-mist"><span className="font-semibold text-blue">{a.title}</span><span className="block text-soft">{a.text}</span></Link></li>)}</ul></div></section>

    {m.features.sector_pages && !!sectors.length && <section className="bg-mist py-12"><div className="wrap"><h2>Industries that build economies</h2><ul className="mt-5 grid gap-x-8 sm:grid-cols-2 lg:grid-cols-4">{sectors.map((x: Row) => <li key={x.id} className="border-t border-[#b9c6de]"><Link href={`/sectors/${x.code}`} className="font-head block py-3.5 font-semibold hover:text-blue hover:underline">{x.name}</Link></li>)}<li className="border-t border-[#b9c6de]"><Link href="/sectors" className="link block py-3.5">All sectors</Link></li></ul></div></section>}

    <section className="wrap grid gap-10 py-12 md:grid-cols-2"><div><h2>How it works</h2><ol className="mt-4 space-y-4">{(f["home.steps"] ?? []).map((x: Row, i: number) => <li key={x.title} className="flex gap-4"><span aria-hidden className="font-head flex size-9 shrink-0 items-center justify-center rounded-full bg-navy font-semibold text-white">{i + 1}</span><p><strong className="block">{x.title}</strong>{x.text}</p></li>)}</ol></div>
      <div><h2>What we promise</h2><ul className="mt-4 space-y-4">{(f["about.promises"] ?? []).map((x: Row) => <li key={x.title}><strong className="block">{x.title}</strong><span className="text-soft">{x.text}</span></li>)}</ul></div></section>

    <section className="wrap"><div className="on-navy rounded-[10px] bg-navy px-6 py-9 text-white md:px-10"><p className="font-head max-w-3xl text-[1.3rem] font-medium leading-snug">{f["about.mission"]}</p><div className="mt-6 flex flex-wrap gap-3"><Link href="/sign-up" className="btn btn-gold">{t("auth.sign_up")}</Link><Link href="/about" className="btn border-white/50 text-white hover:bg-white/10">About Afrivexis</Link></div></div></section>
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify({ "@context": "https://schema.org", "@type": "WebSite", name: "Afrivexis", url: SITE, potentialAction: { "@type": "SearchAction", target: `${SITE}/opportunities?q={search_term_string}`, "query-input": "required name=search_term_string" } }).replace(/</g, "\\u003c") }} />
  </>;
}
