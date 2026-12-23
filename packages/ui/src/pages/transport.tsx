import type { Metadata } from "next";
import { AFRICA, CARRY_BY, LOAD, opts, query, type PageOf } from "@afrivexis/shared";
import { Filters, Pick, Write } from "../filters";
import Link from "../link";
import { Found } from "../lists";
import { TransportRow } from "../transport";
import { Empty, PageHead, Pager } from "../ui";
import { need } from "../lib/server";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "Find a truck or train", description: "Truck and rail companies in Africa. We confirm the legal papers of each one before it shows here.", alternates: { canonical: "/transport" } };
const KEYS = ["q", "from", "to", "mode", "goods", "tonnes", "country", "dangerous"], WEIGHTS = { "1": "1 tonne or more", "8": "8 tonnes or more", "15": "15 tonnes or more", "30": "30 tonnes or more", "100": "100 tonnes or more" };
export default async function Transport({ searchParams }: P) {
  const p = await searchParams, f = Object.fromEntries(KEYS.map((k) => [k, p[k]?.trim()]).filter(([, v]) => v)), list = await need<PageOf>(`/transport${query({ ...f, page: p.page, size: 20 })}`), n = new Intl.DisplayNames(["en"], { type: "region" });
  return <div className="wrap py-8"><PageHead title="Find a truck or train" intro="Companies that move goods by road and rail. A person at Afrivexis confirms the papers the law asks for before a service shows here."><Link className="btn btn-line" href="/transport/rules">Rules for carriers</Link><Link className="btn btn-line" href="/portal/post">Advertise your transport</Link></PageHead>
    <div className="finder"><Filters action="/transport" search={{ value: p.q, label: "What do you need to move?" }} active={Object.keys(f).some((k) => k !== "q")}>
      <Write name="from" label="From" value={p.from} placeholder="Durban" /><Write name="to" label="To" value={p.to} placeholder="Johannesburg" /><Pick name="mode" label="Carried by" value={p.mode} options={opts(CARRY_BY)} any="Truck or train" /><Pick name="goods" label="Kind of load" value={p.goods} options={opts(LOAD)} />
      <Pick name="tonnes" label="Heaviest load" value={p.tonnes} options={opts(WEIGHTS)} /><Pick name="country" label="Country on the route" value={p.country} options={AFRICA.map((c) => ({ value: c, label: n.of(c) ?? c })).sort((a, b) => a.label.localeCompare(b.label))} /><Pick name="dangerous" label="Dangerous goods" value={p.dangerous} options={[{ value: "true", label: "May carry them" }]} />
    </Filters><div className="min-w-0"><Found n={list.total} more={list.more} what={["service", "services"]} />
      {list.items.length ? <ul className="rows">{list.items.map((t) => <TransportRow key={t.id} t={t} />)}</ul> : <Empty title="No carrier matches yet"><p>Try fewer words or only one town, or <Link className="link" href="/orgs">ask several companies for quotations</Link>.</p></Empty>}
      <Pager page={list.page} size={list.size} total={list.total} href={(x) => `/transport${query({ ...f, page: x })}`} /></div></div></div>;
}
