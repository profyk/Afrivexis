import type { Metadata } from "next";
import { EXTRACTIVE_FIELD, FUEL, MINERAL, MINING_WORK, OIL_GAS_WORK, opts, query, type PageOf, type Row } from "@afrivexis/shared";
import { ExtractiveRow } from "../extractives";
import { Filters, Pick } from "../filters";
import Link from "../link";
import { Found } from "../lists";
import { Empty, Note, PageHead, Pager } from "../ui";
import { meta, need } from "../lib/server";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "Mining, oil and gas suppliers", description: "Minerals, fuel, gas, equipment and services in South Africa. A person confirms each licence before an advert shows here.", alternates: { canonical: "/mining-oil-gas" } };
const KEYS = ["q", "field", "activity", "offers", "region_id"];
export default async function Extractives({ searchParams }: P) {
  const p = await searchParams, f = Object.fromEntries(KEYS.map((k) => [k, p[k]?.trim()]).filter(([, v]) => v)), [m, list] = await Promise.all([meta(), need<PageOf>(`/extractives${query({ ...f, page: p.page, size: 20 })}`)]);
  const fuels = Object.fromEntries(Object.entries(FUEL).filter(([k]) => k !== "crude")), works = f.field === "mining" ? MINING_WORK : f.field === "oil_gas" ? OIL_GAS_WORK : { ...MINING_WORK, ...OIL_GAS_WORK }, goods = f.field === "mining" ? MINERAL : f.field === "oil_gas" ? fuels : { ...MINERAL, ...fuels };
  return <div className="wrap py-8"><PageHead title="Mining, oil and gas" intro="Minerals, fuel, gas, equipment and services. A person at Afrivexis confirms the licence with the office that gave it, and looks at each advert, before it shows here."><Link className="btn btn-line" href="/mining-oil-gas/rules">Rules and safety</Link><Link className="btn btn-line" href="/portal/post">Advertise your work</Link></PageHead>
    <div className="finder"><Filters action="/mining-oil-gas" search={{ value: p.q, label: "What do you need?" }} active={Object.keys(f).some((k) => k !== "q")}>
      <Pick name="field" label="Industry" value={p.field} options={opts(EXTRACTIVE_FIELD)} any="Both" /><Pick name="activity" label="Kind of work" value={p.activity} options={opts(works)} /><Pick name="offers" label="Mineral or fuel" value={p.offers} options={opts(goods)} />
      <Pick name="region_id" label="Province" value={p.region_id} options={m.regions.filter((r: Row) => r.country_code === "ZA").map((r: Row) => ({ value: r.id, label: r.name }))} />
    </Filters><div className="min-w-0"><Found n={list.total} more={list.more} what={["advert", "adverts"]} />
      {list.items.length ? <ul className="rows">{list.items.map((a) => <ExtractiveRow key={a.id} a={a} />)}</ul> : <Empty title="No checked supplier matches yet"><p>Try fewer words, or <Link className="link" href="/orgs">ask several companies for quotations</Link>.</p></Empty>}
      <Pager page={list.page} size={list.size} total={list.total} href={(x) => `/mining-oil-gas${query({ ...f, page: x })}`} />
      <div className="mt-8 grid gap-4 md:grid-cols-2"><Note tone="warn" title="Never offered here">Gold, platinum, rough diamonds, explosives, mining rights and fuel “allocations”. If somebody you met on Afrivexis offers one of these, <Link className="link" href="/mining-oil-gas/rules#frauds">read about the frauds</Link> and report it.</Note>
        <Note title="Do you need it moved?"><Link className="link" href="/transport?goods=bulk">Find transport for loose goods</Link>, <Link className="link" href="/transport?dangerous=true">a carrier that may move fuel and gas</Link>, or <Link className="link" href="/transport?mode=storage&dangerous=true">a place to store dangerous goods</Link>.</Note></div></div></div></div>;
}
