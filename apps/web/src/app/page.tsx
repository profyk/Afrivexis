import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { categoryLook, count, daysLeft, sectorIcon, sides, type Look, type PageOf, type Row } from "@afrivexis/shared";
import { FeedCard } from "@afrivexis/ui/feed";
import { Compare } from "@afrivexis/ui/gaps";
import { Icon, Tile } from "@afrivexis/ui/icon";
import { CATEGORY } from "@afrivexis/ui/lists";
import { SITE } from "@afrivexis/ui/lib/env";
import { joinAs } from "@afrivexis/ui/lib/places";
import { Woven } from "@afrivexis/ui/woven";
import { maybe, meta, NONE, site, words } from "@afrivexis/ui/lib/server";

export const metadata: Metadata = { alternates: { canonical: "/" } };
/** The groups of people are edited in the admin panel. Those that lead to a page we know get its picture. */
const AUDIENCE: Record<string, { icon: string; look: Look }> = { "/start": { icon: "bulb-outline", look: "gold" }, "/youth": { icon: "school-outline", look: "blue" }, "/opportunities": { icon: "storefront-outline", look: "clay" }, "/companies": { icon: "basket-outline", look: "teal" }, "/investment": { icon: "trending-up-outline", look: "green" }, "/governments": { icon: "business-outline", look: "navy" } };
/** Days left, large, like a page of a calendar. */
function Left({ at }: { at?: string | null }) {
  const d = daysLeft(at), n = d && /^\d+/.exec(d.text)?.[0];
  return <span className={`flex min-h-16 w-[4.5rem] shrink-0 flex-col items-center justify-center rounded-[10px] px-1 text-center leading-tight ${d?.soon ? "bg-sun text-warn" : "bg-sky text-head"}`}>{n ? <><span className="font-head text-[1.5rem] font-semibold leading-none tabular-nums">{n}</span><span className="mt-1 text-[.8125rem] font-semibold">{d.text.replace(/^\d+ /, "")}</span></> : <span className="text-[.875rem] font-semibold">{d?.text ?? "Open"}</span>}</span>;
}
/** The two ways into the merchant portal. */
const JOIN = [{ title: "Become a merchant", text: "Sell products and services, hire people, ask for prices and show your work. For businesses and individuals.", go: "Open a merchant account", icon: "storefront-outline", paper: "#8f3a17", patch: 3, as: undefined }, { title: "Become an investor", text: "Write what you look for and meet businesses that need funding. We check the key facts on both sides.", go: "Join as an investor", icon: "trending-up-outline", paper: "#0b5c66", patch: 0, as: "investor" }];

/** Four from the guide, each with a page of its own. */
const MINERALS = [["gold", "Gold"], ["tanzanite", "Tanzanite"], ["cobalt", "Cobalt"], ["emerald", "Emerald"]];

export default async function Home() {
  const [s, m, { t }, soon, growth, gaps, news] = await Promise.all([site(), meta(), words(), maybe<PageOf>("/opportunities?sort=closing&size=6", NONE), maybe<Row>("/growth/countries/ZA", { open_opportunities: [] }), maybe<Row[]>("/gaps", []), maybe<Row>("/feed?size=6", { items: [] })]);
  const f = s.fields, open: Row = Object.fromEntries(growth.open_opportunities.map((x: Row) => [x.category, x.open]));
  const sectors = m.sectors.filter((x: Row) => x.featured);
  const ledger = gaps.map((g) => ({ g, pair: sides(g.figures).pairs[0] })).filter((x) => x.pair && x.g.kind === "import").slice(0, 3);
  const audience = (url: string) => AUDIENCE[url] ?? { icon: "arrow-forward-outline", look: "navy" as Look };
  return <>
    <section className="on-navy overflow-hidden bg-navy text-white"><div className="wrap relative grid items-center gap-x-10 pb-24 pt-10 md:grid-cols-[1.25fr_.75fr] lg:grid-cols-[1.15fr_.85fr] lg:pb-28 lg:pt-14">
      <div className="relative z-10"><h1 className="max-w-xl text-[clamp(2.1rem,1.4rem+3.2vw,3.4rem)] text-white">{f["home.title"]}</h1><p className="mt-4 max-w-xl text-[1.1rem] text-[#dbe4f5]">{f["home.intro"]}</p>
        <form action="/opportunities" role="search" className="mt-7 flex max-w-xl gap-2 rounded-[12px] bg-surface p-2"><label htmlFor="q" className="sr-only">{t("home.search")}</label><input id="q" name="q" type="search" placeholder={t("home.search")} className="w-0 min-w-0 grow rounded-[8px] px-3 text-ink placeholder:text-soft" /><button className="btn btn-gold">{t("act.search")}</button></form>
        <p className="mt-5"><Link href="/start" className="font-semibold text-gold underline underline-offset-4">{t("home.new")}</Link></p></div>
      <figure className="skip-low max-md:mt-6"><img src="/brand/africa.svg" alt="" width={612} height={638} className="mx-auto h-auto w-full max-w-44 sm:max-w-72 lg:max-w-[27rem]" /><figcaption className="mt-3 text-center text-[.95rem] text-[#dbe4f5]"><span aria-hidden="true" className="mr-2 inline-block size-3 rounded-[3px] bg-gold" />In gold: South Africa, where we start</figcaption></figure>
    </div><div aria-hidden="true" className="weave" /></section>

    <nav aria-label="Kinds of opportunity" className="wrap relative z-10 -mt-20"><ul className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:gap-4 2xl:grid-cols-6">{Object.entries(CATEGORY).map(([k, l]) => <li key={k} className="card card-link flex flex-col gap-3 sm:flex-row sm:items-center sm:gap-4 lg:p-5 2xl:flex-col 2xl:items-start"><Tile big {...categoryLook(k)} /><span><Link href={`/opportunities?category=${k}`} className="cover font-head block font-semibold leading-snug">{l}</Link>{!!open[k] && <span className="tabular-nums text-soft">{count(open[k])} open</span>}</span></li>)}</ul></nav>

    {f["home.quote"] && <section className="wrap pt-14"><div className="grid gap-x-12 gap-y-9 rounded-[14px] bg-sun p-6 md:p-10 lg:grid-cols-[1.15fr_.85fr] lg:items-center lg:p-14"><div><h2 className="max-w-[12ch] text-[clamp(2.4rem,1.5rem+4.4vw,4.6rem)] leading-[1.04]">{f["home.quote"]}</h2>{f["home.quote_text"] && <p className="mt-5 max-w-lg text-[1.1rem]">{f["home.quote_text"]}</p>}<div className="mt-7 flex flex-wrap gap-3"><Link href="/gaps" className="btn btn-main">See the gaps to fill</Link><Link href="/money" className="btn btn-line">Learn money skills</Link></div></div>
      {!!ledger.length && <div><h3>What South Africa buys and sells</h3><ul className="mt-4 space-y-6">{ledger.map(({ g, pair }) => <li key={g.id}><Link href={`/gaps/${g.slug}`} className="link mb-2 inline-block font-semibold">{g.title}</Link><Compare pair={pair} small /></li>)}</ul><p className="mt-5 text-[.925rem] text-soft">{ledger[0].pair[0].year}, {ledger[0].pair[0].source_name}, in US dollars.</p></div>}</div></section>}

    <section className="wrap py-14"><div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"><h2>Closing soon</h2><Link className="link" href="/opportunities">See all open listings</Link></div>
      {soon.items.length ? <ul className="mt-5 grid gap-3 md:grid-cols-2 lg:gap-4 2xl:grid-cols-3">{soon.items.map((o) => <li key={o.id} className="card card-link flex items-center gap-4 !p-3.5"><Left at={o.closes_at} /><span className="min-w-0"><Link href={`/opportunities/${o.id}`} className="cover block font-semibold">{o.title}</Link><span className="block text-soft">{o.buyer_name}</span></span></li>)}</ul> : <p className="mt-4 text-soft">No open listings yet. New ones appear here as soon as they are checked.</p>}
    </section>

    {m.features.feed && news.items.length > 2 && <section aria-labelledby="new" className="wrap pb-14"><div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"><h2 id="new">What is new</h2><Link className="link" href="/feed">Open the news feed</Link></div>
      <ul className="mt-5 grid gap-3 md:grid-cols-2 lg:gap-4 2xl:grid-cols-3">{news.items.map((c: Row) => <li key={c.key} className="grid min-w-0"><FeedCard c={{ ...c, picture: null }} level={3} /></li>)}</ul></section>}

    <section aria-labelledby="business" className="wrap pb-14"><h2 id="business">Do business on Afrivexis</h2><ul className="mt-5 grid gap-4 md:grid-cols-2">{JOIN.map((x) => <li key={x.title} className="on-navy card-link flex overflow-hidden rounded-[14px] text-white" style={{ background: x.paper }}>
      <div className="flex grow flex-col items-start p-6 lg:p-8"><Icon name={x.icon} className="size-9" /><h3 className="font-head mt-4 text-[1.45rem]">{x.title}</h3><p className="mb-6 mt-2 max-w-sm">{x.text}</p><a href={joinAs(x.as)} className="cover btn btn-gold mt-auto">{x.go}</a></div>
      <div aria-hidden="true" className="hidden w-28 shrink-0 grid-rows-2 sm:grid lg:w-36"><Woven n={x.patch} /><Woven n={x.patch + 1} /></div></li>)}</ul></section>

    {m.features.minerals && <section aria-labelledby="minerals" className="wrap pb-14"><div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"><h2 id="minerals">Know what is under your feet</h2><Link className="link" href="/minerals">All of Africa’s minerals</Link></div>
      <ul className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">{MINERALS.map(([slug, l]) => <li key={slug} className="card card-link overflow-hidden !p-0"><img src={`/minerals/${slug}.webp`} alt="" width={800} height={600} loading="lazy" className="skip-low aspect-[4/3] w-full bg-mist object-cover" /><p className="p-3.5"><Link className="cover font-semibold" href={`/minerals/${slug}`}>{l}</Link></p></li>)}</ul>
      <p className="mt-4 max-w-2xl">Did you find something, or invent something? <Link className="link" href="/credit">Date it and get the credit you deserve</Link>.</p></section>}

    {m.features.farming && <section aria-labelledby="farmers" className="wrap pb-14"><div className="on-navy flex overflow-hidden rounded-[14px] text-white" style={{ background: "#1c5637" }}><div className="grow p-6 lg:p-8"><Icon name="leaf-outline" className="size-9" /><h2 id="farmers" className="mt-4 text-white">Farmers feed Africa</h2><p className="mb-6 mt-2 max-w-xl">Small and large farms show what is ready, how much and where. Buyers ask them directly. For livestock, meat, dairy and prepared food, a person confirms the legal papers first.</p>
      <div className="flex flex-wrap gap-3"><a href={joinAs("farmer")} className="btn btn-gold">Sell what you grow</a><Link href="/farmers" className="btn border-white/50 text-white hover:bg-white/10">Buy from farmers</Link></div></div><div aria-hidden="true" className="hidden w-36 shrink-0 grid-rows-2 lg:grid"><Woven n={1} /><Woven n={5} /></div></div></section>}

    <section className="bg-mist py-14"><div className="wrap"><h2>Who it is for</h2><ul className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 lg:gap-4">{(f["home.audiences"] ?? []).map((a: Row) => <li key={a.url} className="card card-link flex gap-4 lg:p-5"><Tile {...audience(a.url)} /><span><Link href={a.url} className="cover font-head block font-semibold">{a.title}</Link><span className="mt-1 block text-soft">{a.text}</span></span></li>)}</ul></div></section>

    {m.features.sector_pages && !!sectors.length && <section className="wrap pt-14"><div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"><h2>Industries that build economies</h2><Link href="/sectors" className="link">All industries</Link></div><ul className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4 lg:gap-4">{sectors.map((x: Row) => <li key={x.id} className="card card-link flex flex-col gap-3 lg:p-5"><Icon name={sectorIcon(x.code)} className="size-8 text-bronze" /><Link href={`/sectors/${x.code}`} className="cover font-head font-semibold leading-snug">{x.name}</Link></li>)}</ul></section>}

    <section className="wrap grid gap-12 py-14 md:grid-cols-2"><div><h2>How it works</h2><ol className="mt-5 space-y-5">{(f["home.steps"] ?? []).map((x: Row, i: number) => <li key={x.title} className="flex gap-4"><span aria-hidden className="font-head flex size-11 shrink-0 items-center justify-center rounded-full bg-gold text-[1.1rem] font-semibold text-on-gold">{i + 1}</span><p><strong className="block">{x.title}</strong>{x.text}</p></li>)}</ol></div>
      <div><h2>What we promise</h2><ul className="mt-5 space-y-5">{(f["about.promises"] ?? []).map((x: Row) => <li key={x.title} className="tick"><Icon name="shield-checkmark-outline" /><p><strong className="block">{x.title}</strong><span className="text-soft">{x.text}</span></p></li>)}</ul></div></section>

    <section className="wrap"><div className="on-navy overflow-hidden rounded-[14px] bg-navy text-white"><div aria-hidden="true" className="weave" /><div className="px-6 py-9 md:px-10"><p className="font-head max-w-3xl text-[1.3rem] font-medium leading-snug">{f["about.mission"]}</p><div className="mt-6 flex flex-wrap gap-3"><Link href="/sign-up" className="btn btn-gold">{t("auth.sign_up")}</Link><Link href="/about" className="btn border-white/50 text-white hover:bg-white/10">About Afrivexis</Link></div></div></div></section>
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify({ "@context": "https://schema.org", "@type": "WebSite", name: "Afrivexis", url: SITE, potentialAction: { "@type": "SearchAction", target: `${SITE}/opportunities?q={search_term_string}`, "query-input": "required name=search_term_string" } }).replace(/</g, "\\u003c") }} />
  </>;
}
