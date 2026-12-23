import type { Metadata } from "next";
import { AFRICA, day, type Row } from "@afrivexis/shared";
import { Pick } from "../filters";
import { lands, TradeRoute, TradeRule } from "../trade";
import { Note, Out, PageHead } from "../ui";
import { maybe, meta, need } from "../lib/server";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "African trade rules", description: "See which African trade agreement may lower customs duty between two countries, and which proof of origin you need.", alternates: { canonical: "/trade" } };
export default async function Trade({ searchParams }: P) {
  const p = await searchParams, code = (x?: string) => x && /^[A-Z]{2}$/.test(x) ? x : undefined, from = code(p.made_in), to = AFRICA.includes(p.to ?? "") ? p.to : undefined;
  const [d, m, route] = await Promise.all([need("/trade"), meta(), from && to ? maybe<Row | null>(`/trade/route?made_in=${from}&to=${to}`, null) : null]);
  const n = new Intl.DisplayNames(["en"], { type: "region" }), sort = (c: string[]) => c.map((x) => ({ value: x, label: n.of(x) ?? x })).sort((a, b) => a.label.localeCompare(b.label));
  const told = new Set((route?.rules ?? []).map((r: Row) => r.title)), more = d.rules.filter((r: Row) => !told.has(r.title));
  return <div className="wrap max-w-5xl py-8"><PageHead title="African trade rules" intro="Goods made in one African country can often enter another with less customs duty, or none. Check two countries, then ask for the right proof of origin." />
    <form action="/trade" className="grid items-end gap-4 rounded-[14px] bg-mist p-4 sm:grid-cols-[1fr_1fr_auto]"><Pick name="made_in" label="The goods are made in" value={from} any="Choose a country" options={sort([...AFRICA, ...(m.seller_countries ?? []).map((c: Row) => c.code)])} /><Pick name="to" label="They go to" value={to} any="Choose a country" options={sort(AFRICA)} /><button className="btn btn-main">Check</button></form>
    {route && <section className="mt-8" aria-live="polite"><h2 className="mb-3">From {n.of(from!)} to {n.of(to!)}</h2>{from === to ? <Note>Goods that stay in one country pay no customs duty.</Note> : <TradeRoute t={route} />}{!!route.rules.length && <><h3 className="mt-6">What to do</h3><ul className="rows mt-1">{route.rules.map((r: Row) => <TradeRule key={r.title} r={r} />)}</ul></>}</section>}
    <section className="mt-10"><h2>The agreements</h2><div className="mt-4 grid gap-4 md:grid-cols-2">{d.areas.map((a: Row) => { const on = a.members.filter((x: Row) => x.status === "trading"), off = a.members.filter((x: Row) => x.status === "waiting"); return <article key={a.code} className="box"><h3>{a.name}</h3><p className="mt-2">{a.lowers}</p><p className="mt-2">{a.needs}</p><p className="mt-3"><strong>In use in {on.length} countries:</strong> {lands(on.map((x: Row) => x.country_code))}.</p>{off.map((x: Row) => <p key={x.country_code} className="mt-2 text-soft">{n.of(x.country_code)}: {x.note}</p>)}<p className="mt-3 text-[.95rem] text-soft"><Out href={a.source_url}>Official source</Out>, checked on {day(a.checked_on)}</p></article>; })}</div></section>
    {!!more.length && <section className="mt-10"><h2>Good to know</h2><ul className="rows mt-2">{more.map((r: Row) => <TradeRule key={r.title} r={r} />)}</ul></section>}
    <div className="mt-8"><Note title="Information, not advice">Rules change, and each product has its own duty. The customs office of the country the goods enter has the final word. Report a problem at a border on <Out href="https://tradebarriers.africa/">tradebarriers.africa</Out>.</Note></div></div>;
}
