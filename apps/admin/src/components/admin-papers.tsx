"use client";
import { useState } from "react";
import { day, type Field, type Row } from "@afrivexis/shared";
import { FormButton, Head } from "@afrivexis/ui/area";
import { useLoad, View } from "@afrivexis/ui/client";
import { OpenFile } from "@afrivexis/ui/files";
import { Level } from "@afrivexis/ui/lists";
import { Badge, Empty, Facts, Note, Out } from "@afrivexis/ui/ui";
import { Decide, Tabs, useSend } from "./admin";

const proof: Field[] = [{ name: "source", label: "Where did you confirm it?", required: true, max: 200, help: "The register, office or website. The public reads this, so leave out names and numbers.", placeholder: "Phoned the bargaining council" }, { name: "confirmed_until", label: "Confirmed until", kind: "date", required: true, help: "Never later than the paper itself, and at most one year." }];
/** The papers one kind of company sends in. Its adverts are public only while each one is confirmed. `path` is the desk in the backend, and `about` says which work a paper is for. */
export function PaperDesk({ title, path, about }: { title: string; path: string; about: (p: Row) => string }) {
  const [tab, set] = useState("waiting"), l = useLoad<Row[]>(`${path}?status=${tab}`), send = useSend(l.reload);
  return <><Head title={title} intro="Confirm each paper with the office that gave it. A paper alone proves little, because false ones are common. The company reads your reason." /><Tabs label="Show" value={tab} set={set} items={{ waiting: "To check", confirmed: "Confirmed", refused: "Sent back" }} />
    <View from={l}>{(d) => d.length ? <ul className="space-y-6">{d.map((p) => <li key={p.id} className="box"><div className="flex flex-wrap items-center gap-2 [&_.badge]:whitespace-normal"><Badge tone="info">{about(p)}</Badge><Level level={p.verification_level} />{p.renewal && tab === "waiting" && <Badge tone="gold">Renewal, the old one is still valid</Badge>}{!p.applies && <Badge tone="warn">Says it does not apply</Badge>}</div>
      <h2 className="mt-2">{p.title}</h2><p className="text-soft">{p.company}{p.registration_number && `, registration ${p.registration_number}`}. Sent {day(p.created_at)}.</p><p className="my-3 max-w-3xl whitespace-pre-line">{p.details}</p>
      <Facts items={[["Number", p.number], ["Valid until", p.valid_until && day(p.valid_until)], ["Copy", p.file_id && <OpenFile id={p.file_id} name="Open the file" />], ["Confirmed at", p.source], ["Confirmed until", p.confirmed_until && day(p.confirmed_until)], ["Note to the company", p.note]]} />
      <div className="mt-4"><Note title="How to check">{p.how_to_check}</Note></div>{p.law ? <details className="mt-3"><summary className="inline-block py-1 text-blue">{p.rule}</summary><p className="mt-1 max-w-3xl">{p.law} <Out href={p.source_url}>Read the official source</Out></p></details> : <p className="mt-3 text-soft">The rule behind this paper must be read again. Look under Trade rules.</p>}
      {tab !== "refused" && <div className="mt-5 flex flex-wrap gap-2">{tab === "confirmed" ? <FormButton className="btn btn-bad btn-small" label="Withdraw it" fields={[{ name: "note", label: "Tell the company why", kind: "long", required: true, help: "Adverts that need this paper leave the public pages at once." }]} send={(v) => send("POST", `${path}/${p.id}`, { ...v, approve: false, version: p.created_at })} /> : <Decide yes="Confirm" extra={proof} send={(approve, v) => send("POST", `${path}/${p.id}`, { ...v, approve, version: p.created_at })} />}</div>}</li>)}</ul> : <Empty title="Nothing here" />}</View></>;
}
