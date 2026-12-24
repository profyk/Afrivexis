import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { AFRICA, AFRICAN_COUNTRIES, FEED_SHOW, FEED_VIEW, feedQuery, feedShows, query, type Row } from "@afrivexis/shared";
import { Feed, FeedPeople } from "@afrivexis/ui/feed";
import { PickCountry } from "@afrivexis/ui/filters";
import { PageHead } from "@afrivexis/ui/ui";
import { meta, need } from "@afrivexis/ui/lib/server";

export const metadata: Metadata = { title: "News feed", description: "New tenders, funding, jobs, harvests, products, finished work and free lessons from across Africa, in one place.", alternates: { canonical: "/feed" } };
export default async function NewsFeed({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const p = await searchParams, m = await meta(), view = p.view && p.view in FEED_VIEW ? p.view : "all", show = p.show && p.show in FEED_SHOW ? p.show : undefined, country = p.country && AFRICA.includes(p.country) ? p.country : undefined;
  // Everybody's feed is drawn here, so that it opens fast and works without scripts. A person's own feed is loaded by their browser.
  const first = view === "all" ? await need<Row>(`/feed${query(feedQuery({ show, country, cursor: p.cursor }))}`) : { items: [], next: null };
  const to = (x: Row) => `/feed${query(feedQuery({ view, show, country, ...x }))}`, chip = "btn btn-line btn-small aria-[current=page]:bg-navy aria-[current=page]:text-white", more = "text-[1.05rem] font-semibold px-1 py-2.5 border-b-[3px] border-transparent hover:text-blue aria-[current=page]:border-gold aria-[current=page]:text-head text-soft";
  return <div className="wrap py-8"><PageHead title="News feed" intro="New tenders, money, jobs, products, finished work and lessons, in one place. Nobody can pay for a higher place, and adverts say so." />
    <nav aria-label="Whose feed"><ul className="mb-4 flex gap-5 border-b border-line">{Object.entries(FEED_VIEW).map(([k, l]) => <li key={k} className="-mb-px flex"><Link className={more} aria-current={view === k ? "page" : undefined} href={k === "all" ? `${to({ view: k })}${to({ view: k }).includes("?") ? "&" : "?"}view=all` : to({ view: k })}>{l}</Link></li>)}</ul></nav>
    <nav aria-label="Kind of post"><ul className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-2 md:mx-0 md:flex-wrap md:px-0">{[["", "All kinds"], ...feedShows(m.features).map((k) => [k, FEED_SHOW[k]])].map(([k, l]) => <li key={k} className="shrink-0"><Link className={chip} aria-current={(show ?? "") === k ? "page" : undefined} href={to({ show: k || undefined })}>{l}</Link></li>)}</ul></nav>
    <div className="mt-5 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem] lg:grid-rows-[auto_1fr] lg:gap-x-8 xl:gap-x-12">
      <form action="/feed" className="flex items-end gap-2 border-line lg:col-start-2 lg:block lg:rounded-[10px] lg:border lg:bg-surface lg:p-[1.1rem]">{view !== "all" && <input type="hidden" name="view" value={view} />}{show && <input type="hidden" name="show" value={show} />}<div className="min-w-0 grow"><PickCountry name="country" label="Country" value={country} options={AFRICAN_COUNTRIES()} any="All countries" /></div><button className="btn btn-line lg:mt-3">Show</button></form>
      <div className="min-w-0 lg:col-start-1 lg:row-span-2 lg:row-start-1"><Feed key={JSON.stringify([view, show, country, p.cursor])} first={first} plain={!p.view && !show && !country && !p.cursor} view={view} show={show} country={country} /></div>
      <div className="lg:sticky lg:top-20 lg:col-start-2"><FeedPeople /></div></div></div>;
}
