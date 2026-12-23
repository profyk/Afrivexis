import type { Metadata } from "next";
import { AFRICA, opts, PRODUCE, query, type PageOf, type Row } from "@afrivexis/shared";
import { ProduceCard } from "../farming";
import { Filters, Pick, Write } from "../filters";
import Link from "../link";
import { Found } from "../lists";
import { Empty, Note, PageHead, Pager } from "../ui";
import { meta, need } from "../lib/server";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "Buy from farmers", description: "Vegetables, fruit, grain, eggs, animals and other farm products, direct from small and large farms in South Africa.", alternates: { canonical: "/farmers" } };
const KEYS = ["q", "kind", "region_id", "town", "on", "handover", "exports_to"];
export default async function Farmers({ searchParams }: P) {
  const p = await searchParams, f = Object.fromEntries(KEYS.map((k) => [k, p[k]?.trim()]).filter(([, v]) => v)), [list, m] = await Promise.all([need<PageOf>(`/farming${query({ ...f, page: p.page, size: 24 })}`), meta()]), n = new Intl.DisplayNames(["en"], { type: "region" });
  return <div className="wrap py-8"><PageHead title="Buy from farmers" intro="See what is ready, how much and where, and ask the farm directly. We confirm the legal papers for cattle, sheep, goats, pigs, meat, dairy and prepared food before they show here."><Link className="btn btn-line" href="/farmers/rules">Rules for farmers</Link><Link className="btn btn-line" href="/portal/post">Sell what you grow</Link></PageHead>
    <div className="finder"><Filters action="/farmers" search={{ value: p.q, label: "What do you want to buy?" }} active={Object.keys(f).some((k) => k !== "q")}>
      <Pick name="kind" label="Kind" value={p.kind} options={opts(PRODUCE)} /><Pick name="region_id" label="Province" value={p.region_id} options={m.regions.filter((r: Row) => r.country_code === "ZA").map((r: Row) => ({ value: r.id, label: r.name }))} /><Write name="town" label="Near town" value={p.town} placeholder="Tzaneen" /><Write name="on" label="I need it on" type="date" value={p.on} />
      <Pick name="handover" label="Who moves it" value={p.handover} options={[{ value: "collect", label: "I collect" }, { value: "deliver", label: "The farmer delivers" }]} /><Pick name="exports_to" label="Can be sent to" value={p.exports_to} options={AFRICA.filter((c) => c !== "ZA").map((c) => ({ value: c, label: n.of(c) ?? c })).sort((a, b) => a.label.localeCompare(b.label))} />
    </Filters><div className="min-w-0"><Found n={list.total} more={list.more} what={["harvest", "harvests"]} />
      {list.items.length ? <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{list.items.map((x) => <ProduceCard key={x.id} f={x} />)}</ul> : <Empty title="Nothing matches yet"><p>Try fewer words or another province, or <Link className="link" href="/orgs">ask several farms for a price</Link>.</p></Empty>}
      <Pager page={list.page} size={list.size} total={list.total} href={(x) => `/farmers${query({ ...f, page: x })}`} />
      <div className="mt-8"><Note title="Pay safely">Criminals copy the names of real farms and suppliers. Be careful with a price far below the others, and see the goods before you pay. Afrivexis never asks you for money for a load.</Note></div></div></div></div>;
}
