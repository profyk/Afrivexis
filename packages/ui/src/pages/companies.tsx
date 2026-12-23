import type { Metadata } from "next";
import { COMPANY_TYPE, opts, OWNERSHIP, query, type PageOf, type Row } from "@afrivexis/shared";
import { Filters, Pick } from "../filters";
import Link from "../link";
import { CompanyRow, Found } from "../lists";
import { Empty, PageHead, Pager } from "../ui";
import { meta, need } from "../lib/server";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "Companies in Africa", description: "Find manufacturers, transporters, growers and other suppliers. See exactly what was checked for each one.", alternates: { canonical: "/companies" } };
const KEYS = ["q", "country", "region_id", "sector_id", "company_type", "export_market", "min_level", "role", "size_range", "label", "origin"];
/** Sector questions become filters: `d_cold_storage=yes` asks for companies that have cold storage. */
export default async function Companies({ searchParams }: P) {
  const p = await searchParams, m = await meta();
  const sector = m.sectors.find((s: Row) => s.id === p.sector_id);
  const extra: Row[] = sector ? m.sector_fields.filter((f: Row) => f.filterable && [sector.id, sector.parent_id].includes(f.sector_id)) : [];
  const f = Object.fromEntries(KEYS.map((k) => [k, p[k]]).filter(([, v]) => v)), detail = extra.filter((x) => p[`d_${x.key}`]);
  const list = await need<PageOf>(`/companies${query({ ...f, detail: detail.map((x) => `${x.key}:${p[`d_${x.key}`]}`), page: p.page })}`);
  const here = { ...f, ...Object.fromEntries(detail.map((x) => [`d_${x.key}`, p[`d_${x.key}`]])) };
  return <div className="wrap py-8"><PageHead title="Companies" intro="Suppliers and buyers who published their own page. A badge shows what we checked and when."><Link className="btn btn-line" href="/products">Search products</Link></PageHead>
    <div className="finder"><Filters action="/companies" search={{ value: p.q, label: "What do you need?" }} active={Object.keys(here).some((k) => k !== "q")}>
      <Pick name="sector_id" label="Sector" value={p.sector_id} options={m.sectors.map((s: Row) => ({ value: s.id, label: s.name })).sort((a: Row, b: Row) => a.label.localeCompare(b.label))} />
      <Pick name="company_type" label="Type" value={p.company_type} options={opts(COMPANY_TYPE)} /><Pick name="region_id" label="Province or region" value={p.region_id} options={m.regions.map((r: Row) => ({ value: r.id, label: r.name }))} />
      <Pick name="country" label="Works in" value={p.country} options={m.countries.map((c: Row) => ({ value: c.code, label: c.name }))} /><Pick name="min_level" label="Checks" value={p.min_level} options={opts({ 1: "Level 1 or more", 2: "Level 2 or more", 3: "Level 3 or more" })} /><Pick name="role" label="Buys or sells" value={p.role} options={opts({ supplies: "Sells", buys: "Buys" })} />
      {m.features.international_sellers && <Pick name="origin" label="Where they are" value={p.origin} options={opts({ africa: "In Africa", international: "Outside Africa" })} any="Everywhere, Africa first" />}<Pick name="size_range" label="Size" value={p.size_range} options={opts({ "1": "1 person", "2-9": "2 to 9 people", "10-49": "10 to 49 people", "50-249": "50 to 249 people", "250+": "250 or more" })} /><Pick name="label" label="Ownership" value={p.label} options={opts(OWNERSHIP)} />
      {extra.map((x) => x.kind === "number" ? <div key={x.key}><label className="mb-1 block font-medium" htmlFor={x.key}>{x.label}, at least{x.unit && ` (${x.unit})`}</label><input id={x.key} name={`d_${x.key}`} inputMode="numeric" className="field" defaultValue={p[`d_${x.key}`]} /></div> : <Pick key={x.key} name={`d_${x.key}`} label={x.label} value={p[`d_${x.key}`]} options={x.kind === "yes_no" ? opts({ yes: "Yes" }) : x.options.map((o: string) => ({ value: o, label: o }))} />)}
    </Filters><div className="min-w-0">
    <Found n={list.total} more={list.more} what={["company", "companies"]} />{list.items.length ? <ul className="rows">{list.items.map((c) => <CompanyRow key={c.id} c={c} regions={m.regions} />)}</ul> : <Empty title="No company matches yet"><p>Try fewer filters or a wider place.</p></Empty>}
    <Pager page={list.page} size={list.size} total={list.total} href={(x) => `/companies${query({ ...here, page: x })}`} /></div></div>
  </div>;
}
