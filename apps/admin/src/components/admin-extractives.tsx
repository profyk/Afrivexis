"use client";
import { useState } from "react";
import { day, EXTRACTIVE_WORK, offerLabels, type Row } from "@afrivexis/shared";
import { FormButton, Head } from "@afrivexis/ui/area";
import { useLoad, View } from "@afrivexis/ui/client";
import { amount, handover, work } from "@afrivexis/ui/extractives";
import { Level, price } from "@afrivexis/ui/lists";
import { Badge, Empty, Facts, Note } from "@afrivexis/ui/ui";
import { Decide, Tabs, useSend } from "./admin";
import { PaperDesk } from "./admin-papers";

/** Two looks at every mining, oil or gas company: first its licence and papers, then the advert itself. */
export function Extractives() {
  const [part, set] = useState("papers");
  return <><Tabs label="Mining, oil and gas" value={part} set={set} items={{ papers: "Papers", adverts: "Adverts" }} />{part === "papers" ? <PaperDesk title="Mining, oil and gas papers" path="/desk/extractives" about={(p) => p.activities.map((k: string) => EXTRACTIVE_WORK[k as keyof typeof EXTRACTIVE_WORK] ?? k).join(", ")} /> : <Adverts />}</>;
}
function Adverts() {
  const [tab, set] = useState("waiting"), l = useLoad<Row[]>(`/desk/extractives/adverts?status=${tab}`), send = useSend(l.reload), path = (a: Row) => `/desk/extractives/adverts/${a.id}`;
  return <><Head title="Mining, oil and gas adverts" intro="Read each advert before buyers do. It must fit what the licence allows, and it may not offer gold, platinum, rough diamonds, explosives, mining rights or fuel allocations." /><Tabs label="Show" value={tab} set={set} items={{ waiting: "To check", approved: "Approved", refused: "Sent back" }} />
    <View from={l}>{(d) => d.length ? <ul className="space-y-6">{d.map((a) => <li key={a.id} className="box"><div className="flex flex-wrap items-center gap-2"><Badge tone="info">{work(a)}</Badge><Level level={a.verification_level} />{a.missing.length ? <Badge tone="warn">Papers first</Badge> : <Badge tone="good">Papers confirmed</Badge>}</div>
      <h2 className="mt-2">{a.title}</h2><p className="text-soft">{a.company}{a.registration_number && `, registration ${a.registration_number}`}. Changed {day(a.updated_at)}.</p><p className="my-3 max-w-3xl whitespace-pre-line">{a.description}</p>
      {!!a.warnings.length && <div className="mb-4"><Note tone="bad" title="Signs of a scam in this text"><ul className="list-disc pl-5">{a.warnings.map((w: Row) => <li key={w.code}>{w.advice}</li>)}</ul></Note></div>}
      <Facts items={[["Offers", offerLabels(a.activity, a.offers)], ["Place", [a.place, a.region].filter(Boolean).join(", ")], ["Quality", a.grade], ["Tested by", a.tested_by], ["Most in a month", amount(a)], ["Smallest order", a.minimum_order], ["How the buyer gets it", handover(a)], ["Price", price(a)], ["Note to the company", a.review_note]]} />
      {a.missing.length ? <div className="mt-4"><Note tone="warn" title="Confirm these papers first">{a.missing.join(", ")}.</Note></div> : !!a.papers?.length && <details className="mt-3"><summary className="inline-block py-1 text-blue">What the confirmed papers say</summary><ul className="mt-2 space-y-2">{a.papers.map((p: Row) => <li key={p.title}><strong>{p.title}.</strong> {p.details} <span className="text-soft">{p.note}</span></li>)}</ul></details>}
      {tab === "waiting" && <div className="mt-4"><Note title="Questions to ask yourself">Is this what the licence covers, at this place? Is the amount possible for a company of this size? Is the price close to what others ask? Does it ask for money before the buyer has seen anything?</Note></div>}
      {tab !== "refused" && <div className="mt-5 flex flex-wrap gap-2">{tab === "approved" ? <FormButton className="btn btn-bad btn-small" label="Take it down" fields={[{ name: "note", label: "Tell the company why", kind: "long", required: true, help: "The advert leaves the public pages at once." }]} send={(v) => send("POST", path(a), { ...v, approve: false, version: a.updated_at })} /> : a.missing.length ? <FormButton className="btn btn-bad btn-small" label="Send it back" fields={[{ name: "note", label: "Tell the company why", kind: "long", required: true }]} send={(v) => send("POST", path(a), { ...v, approve: false, version: a.updated_at })} /> : <Decide yes="Approve" send={(approve, v) => send("POST", path(a), { ...v, approve, version: a.updated_at })} />}</div>}</li>)}</ul> : <Empty title="Nothing here" />}</View></>;
}
