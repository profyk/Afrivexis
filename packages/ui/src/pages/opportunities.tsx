import type { Metadata } from "next";
import Link from "../link";
import { categoryLook, day, GROUPS, opts, query, TYPES, type PageOf, type Row } from "@afrivexis/shared";
import { Icon } from "../icon";
import { Filters, Pick, PickCountry } from "../filters";
import { CATEGORY, Found, OppRow } from "../lists";
import { OfficialPlaces } from "../official";
import { SaveSearch } from "../save-search";
import { Empty, PageHead, Pager } from "../ui";
import { CONNECTED } from "../lib/env";
import { maybe, meta, need, words } from "../lib/server";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export async function generateMetadata({ searchParams }: P): Promise<Metadata> {
  const p = await searchParams, name = CATEGORY[p.category ?? ""] ?? "Opportunities";
  return { title: `${name} in Africa`, description: `Open ${name.toLowerCase()} with a link to every original notice and the date it was last checked.`, alternates: { canonical: p.category ? `/opportunities?category=${p.category}` : "/opportunities" }, robots: p.q || p.page ? { index: false } : undefined };
}
const KEYS = ["q", "category", "type", "country", "region_id", "sector_id", "procurement_class", "status", "closing_within", "group", "pay", "sort"];
export default async function Opportunities({ searchParams }: P) {
  const p = await searchParams;
  const f = Object.fromEntries(KEYS.map((k) => [k, p[k]]).filter(([, v]) => v));
  const [m, { t }] = await Promise.all([meta(), words()]);
  const [list, stats] = await Promise.all([need<PageOf>(`/opportunities${query({ ...f, page: p.page })}`), maybe<Row>("/opportunities/stats", { sources: [] })]);
  const searched = Object.keys(f).some((k) => k !== "category");
  const tab = (c?: string) => `/opportunities${query({ ...f, category: c, type: undefined, procurement_class: undefined, pay: undefined })}`;
  return <div className="wrap py-8"><PageHead title={CATEGORY[p.category ?? ""] ?? "Opportunities"} intro="Free to search. Every listing links to its original notice, and you always apply there." />
    <nav aria-label="Kinds" className="-mx-4 mb-5 overflow-x-auto px-4"><ul className="flex gap-2 whitespace-nowrap lg:flex-wrap">{[["", "All"], ...Object.entries(CATEGORY)].map(([k, l]) => <li key={k}><Link href={tab(k || undefined)} aria-current={(p.category ?? "") === k ? "page" : undefined} className="flex items-center gap-2 rounded-full border border-line px-3.5 py-2 font-medium hover:bg-sky aria-[current=page]:border-navy aria-[current=page]:bg-navy aria-[current=page]:text-white">{k && <Icon name={categoryLook(k).icon} className="size-5" />}{l}</Link></li>)}</ul></nav>
    <div className="finder"><Filters action="/opportunities" keep={{ category: p.category }} search={{ value: p.q, label: t("home.search") }} active={KEYS.slice(2).some((k) => p[k])}>
      {p.category && <Pick name="type" label="Type" value={p.type} options={opts(TYPES[p.category] ?? {})} />}
      <PickCountry name="country" label="Country" value={p.country} />
      <Pick name="region_id" label="Province or region" value={p.region_id} options={m.regions.map((r: Row) => ({ value: r.id, label: r.name }))} />
      <Pick name="sector_id" label="Sector" value={p.sector_id} options={m.sectors.map((s: Row) => ({ value: s.id, label: s.name })).sort((a: Row, b: Row) => a.label.localeCompare(b.label))} />
      {(!p.category || p.category === "procurement") && <Pick name="procurement_class" label="Goods, works or services" value={p.procurement_class} options={opts({ goods: "Goods", works: "Works", services: "Services" })} />}
      <Pick name="group" label="Set aside for" value={p.group} options={opts(GROUPS)} any="Anyone" />
      {p.category === "work" && <Pick name="pay" label="Pay" value={p.pay} options={opts({ paid: "Paid", training: "Training with allowance", unpaid: "Unpaid", volunteer: "Volunteer" })} />}
      <Pick name="closing_within" label="Closing within" value={p.closing_within} options={opts({ 7: "7 days", 14: "14 days", 30: "30 days", 90: "90 days" })} any="Any time" />
      <Pick name="status" label="Status" value={p.status} options={opts({ verified: "Checked by our team", closed: "Closed", all: "All" })} any="Open" />
      <Pick name="sort" label="Order" value={p.sort} options={opts({ newest: "Newest first", relevance: "Best match" })} any="Closing first" />
    </Filters><div className="min-w-0">
    <div className="mb-3 flex flex-wrap items-start justify-between gap-x-3"><Found n={list.total} more={list.more} what={["listing", "listings"]} /><SaveSearch filters={f} /></div>
    {list.items.length ? <ul className="rows">{list.items.map((o) => <OppRow key={o.id} o={o} regions={m.regions} />)}</ul> : <><Empty title={searched ? t("opp.none") : "We have no listings of this kind yet"}><p>{CONNECTED ? "You can save this search and we will tell you when something new appears." : searched ? "Try fewer words, or choose another kind above." : "New ones appear here when they are published."}</p></Empty>{(!p.country || p.country === "ZA") && <OfficialPlaces kind={p.category ?? p.group ?? ""} />}</>}
    <Pager page={list.page} size={list.size} total={list.total} href={(x) => `/opportunities${query({ ...f, page: x })}`} /></div></div>
    {!!stats.sources?.length && <section className="mt-12 border-t border-line pt-6"><h2>Where these come from</h2><p className="mt-1 text-soft">Once a person has confirmed a source, the date stands beside it. <Link className="link" href="/sources">How we check our sources</Link></p><ul className="mt-3 space-y-2">{stats.sources.map((s: Row) => <li key={s.name}><a href={s.url} className="link" rel="noopener noreferrer" target="_blank">{s.name}</a>{s.confirmed_at && <span className="text-good"> Confirmed on {day(s.confirmed_at)}.</span>}{s.attribution && <span className="text-soft"> {s.attribution}</span>}{s.last_success_at && <span className="block text-soft">Last read on {day(s.last_success_at)}.</span>}{s.known_gaps && <span className="block text-soft">{s.known_gaps}</span>}</li>)}</ul></section>}
  </div>;
}
