import type { Metadata } from "next";
import { opts, PRODUCE, type Row } from "@afrivexis/shared";
import { FarmRule } from "../farming";
import Link from "../link";
import { Badge, Empty, Note, PageHead } from "../ui";
import { need } from "../lib/server";

type P = { searchParams: Promise<{ kind?: string }> };
export const metadata: Metadata = { title: "Rules for farmers", description: "What the law in South Africa asks when you sell crops, animals, eggs, milk, meat or prepared food, with the official source of each rule.", alternates: { canonical: "/farmers/rules" } };
export default async function Rules({ searchParams }: P) {
  const asked = (await searchParams).kind, kind = asked && asked in PRODUCE ? asked : undefined, d = await need(`/farming/rules?country_code=ZA${kind ? `&kind=${kind}` : ""}`), name = (k: string) => PRODUCE[k as keyof typeof PRODUCE];
  return <div className="wrap py-8"><PageHead back={{ href: "/farmers", label: "Buy from farmers" }} title="Rules for farmers" intro="South Africa. Choose what you sell and read only the rules for it, each with its official source."><Link className="btn btn-main" href="/portal/post">Sell what you grow</Link></PageHead>
    <nav aria-label="What do you sell?"><ul className="mb-8 flex flex-wrap gap-2">{[{ value: "", label: "Everything" }, ...opts(PRODUCE)].map((o) => <li key={o.value}><Link className="btn btn-line btn-small aria-[current=page]:bg-navy aria-[current=page]:text-white" aria-current={(kind ?? "") === o.value ? "page" : undefined} href={`/farmers/rules${o.value ? `?kind=${o.value}` : ""}`}>{o.label}</Link></li>)}</ul></nav>
    <section className="mb-10 max-w-[52rem]"><h2>Papers we confirm first</h2>{d.papers.length ? <ul className="rows mt-2">{d.papers.map((p: Row) => <li key={p.code} className="flex flex-wrap items-center justify-between gap-2 py-3"><a className="font-semibold hover:underline" href={`#${p.rule_code}`}>{p.title}</a><span className="flex flex-wrap gap-2">{p.produce.map((k: string) => <Badge key={k} tone="info">{name(k)}</Badge>)}</span></li>)}</ul> : <p className="mt-2">None. Your harvest shows as soon as you agree to the rules below.</p>}</section>
    <section className="max-w-[52rem]"><h2>What the law asks</h2>{d.rules.length ? <ol className="rows mt-2">{d.rules.map((r: Row) => <FarmRule key={r.code} r={r} id={r.code} />)}</ol> : <Empty title="We are reading these rules again"><p>They come back once a person has checked them.</p></Empty>}</section>
    {!!d.help.length && <section className="mt-10 max-w-[52rem]"><h2>Help for farmers</h2><ul className="rows mt-2">{d.help.map((r: Row) => <FarmRule key={r.code} r={r} />)}</ul></section>}
    <div className="mt-8 max-w-[52rem]"><Note tone="warn" title="Information, not legal advice">Rules change, and your municipality or province can add its own. Ask the office that gives the paper before you act.</Note></div></div>;
}
