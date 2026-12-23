import type { Metadata } from "next";
import { AFRICA, CARRIERS, CARRY_BY, LOAD, opts, query, type PageOf } from "@afrivexis/shared";
import { Filters, Pick, Write } from "../filters";
import Link from "../link";
import { Found } from "../lists";
import { CarrierIcon, TransportRow } from "../transport";
import { Empty, PageHead, Pager } from "../ui";
import { need } from "../lib/server";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "Find transport by road, rail, air and sea", description: "Trucks, trains, air cargo, shipping lines, freight forwarders, customs agents and warehouses in Africa. We confirm the legal papers of each one before it shows here.", alternates: { canonical: "/transport" } };
const KEYS = ["q", "from", "to", "mode", "goods", "tonnes", "country", "dangerous"], WEIGHTS = { "1": "1 tonne or more", "8": "8 tonnes or more", "15": "15 tonnes or more", "30": "30 tonnes or more", "100": "100 tonnes or more" };
export default async function Transport({ searchParams }: P) {
  const p = await searchParams, f = Object.fromEntries(KEYS.map((k) => [k, p[k]?.trim()]).filter(([, v]) => v)), list = await need<PageOf>(`/transport${query({ ...f, page: p.page, size: 20 })}`), n = new Intl.DisplayNames(["en"], { type: "region" });
  return <div className="wrap py-8"><PageHead title="Find transport" intro="By road, rail, air and sea, and the companies that clear, handle and store your goods. A person at Afrivexis confirms the papers the law asks for before a service shows here."><Link className="btn btn-line" href="/transport/rules">Rules and licences</Link><Link className="btn btn-line" href="/portal/post">Advertise your transport</Link></PageHead>
    <nav aria-label="Kinds of transport" className={`mb-6 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5 ${Object.keys(f).length ? "max-sm:hidden" : ""}`}>{Object.entries(CARRIERS).filter(([k]) => k !== "any").map(([k, name]) => <Link key={k} href={`/transport?mode=${k}`} aria-current={p.mode === k ? "true" : undefined} className={`card card-link flex items-center gap-3 !p-3 font-semibold leading-tight ${p.mode === k ? "!border-blue" : ""}`}><CarrierIcon mode={k} />{name}</Link>)}</nav>
    <div className="finder"><Filters action="/transport" search={{ value: p.q, label: "What do you need to move?" }} active={Object.keys(f).some((k) => k !== "q")}>
      <Write name="from" label="From" value={p.from} placeholder="Durban" /><Write name="to" label="To" value={p.to} placeholder="Johannesburg" /><Pick name="mode" label="Kind of service" value={p.mode} options={opts(CARRY_BY)} any="Every kind" /><Pick name="goods" label="Kind of load" value={p.goods} options={opts(LOAD)} />
      <Pick name="tonnes" label="Heaviest load" value={p.tonnes} options={opts(WEIGHTS)} /><Pick name="country" label="Country" value={p.country} options={AFRICA.map((c) => ({ value: c, label: n.of(c) ?? c })).sort((a, b) => a.label.localeCompare(b.label))} /><Pick name="dangerous" label="Dangerous goods" value={p.dangerous} options={[{ value: "true", label: "May take them" }]} />
    </Filters><div className="min-w-0"><Found n={list.total} more={list.more} what={["service", "services"]} />
      {list.items.length ? <ul className="rows">{list.items.map((t) => <TransportRow key={t.id} t={t} />)}</ul> : <Empty title="No company matches yet"><p>Try fewer words or only one town, or <Link className="link" href="/orgs">ask several companies for quotations</Link>.</p></Empty>}
      <Pager page={list.page} size={list.size} total={list.total} href={(x) => `/transport${query({ ...f, page: x })}`} /></div></div></div>;
}
