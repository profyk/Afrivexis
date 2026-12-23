import type { Metadata } from "next";
import { CARRIERS, day, PAPER_WHEN, type Row } from "@afrivexis/shared";
import Link from "../link";
import { CarrierIcon } from "../transport";
import { Badge, Empty, Note, Out, PageHead } from "../ui";
import { need } from "../lib/server";

export const metadata: Metadata = { title: "Rules for transport companies", description: "The licences a transport company in South Africa needs by road, rail, air and sea, the labour agreements for its workers, and the official source of each rule.", alternates: { canonical: "/transport/rules" } };
export default async function Rules() {
  const d = await need("/transport/rules?country_code=ZA"), at = (mode: string): Row[] => d.papers.filter((p: Row) => p.mode === mode || p.mode === "any"), kinds = Object.entries(CARRIERS).filter(([mode]) => mode !== "any");
  return <div className="wrap py-8"><PageHead back={{ href: "/transport", label: "Find transport" }} title="Rules for transport companies" intro="South Africa. What we ask each company for before its services are public, and the law or agreement behind each paper."><Link className="btn btn-main" href="/portal/post">Advertise your transport</Link></PageHead>
    <nav aria-label="Kinds of transport" className="mb-6 flex flex-wrap gap-2">{kinds.map(([mode, name]) => <a key={mode} className="btn btn-line btn-small" href={`#for-${mode}`}>{name}</a>)}</nav>
    <div className="mb-10 grid items-start gap-6 md:grid-cols-2">{kinds.map(([mode, name]) => <section key={mode} id={`for-${mode}`} className="box scroll-mt-24"><div className="mb-3 flex items-center gap-3"><CarrierIcon mode={mode} /><h2>{name}</h2></div><ul className="rows">{at(mode).map((p) => <li key={p.code} className="flex flex-wrap items-center justify-between gap-2 py-3"><a className="font-semibold hover:underline" href={`#${p.rule_code}`}>{p.title}</a>{PAPER_WHEN[p.applies] && <Badge tone="info">{PAPER_WHEN[p.applies].replace(/^./, (x: string) => x.toUpperCase())}</Badge>}</li>)}</ul></section>)}</div>
    <h2>The law, the labour agreements and the African treaties</h2>{d.rules.length ? <ol className="rows mt-2 max-w-[52rem]">{d.rules.map((r: Row) => <li key={r.code} id={r.code} className="scroll-mt-24 py-5"><h3 className="text-[1.1rem]">{r.title}</h3><p className="mt-1">{r.body}</p><p className="mt-1.5 text-[.95rem] text-soft"><Out href={r.source_url}>Read the official source</Out>. We read it on {day(r.checked_on)}, and read it again by {day(r.check_again_on)}.</p></li>)}</ol> : <Empty title="We are reading these rules again"><p>They come back once a person has checked them.</p></Empty>}
    <div className="mt-8 grid max-w-[52rem] gap-4"><Note title="What a union’s name means here">We name unions and agreements so that companies, workers and clients know which rules hold. It does not mean that a union supports a company or Afrivexis. Workers with a question can go to their union, the bargaining council or the Department of Employment and Labour.</Note><Note tone="warn" title="Information, not legal advice">Rules change, and other rules can apply to your load. Ask the office that gives the permit, or a lawyer, before you act.</Note></div></div>;
}
