"use client";
import { useState } from "react";
import { AFRICA, day, moment, words, type Field, type PageOf, type Row } from "@afrivexis/shared";
import { FormButton, Head } from "@afrivexis/ui/area";
import { Act, useApp, useLoad, View } from "@afrivexis/ui/client";
import Link from "@afrivexis/ui/link";
import { MINERAL_KIND } from "@afrivexis/ui/minerals";
import { Badge, Empty, Facts, Note, Out } from "@afrivexis/ui/ui";
import { type AdminProps, country, Decide, Pages, pick, reason, Tabs, useSend } from "./admin";

const KIND: Record<string, string> = { mineral: "Mineral or stone", invention: "Invention", knowledge: "Old knowledge" };
const STATE: Record<string, string> = { sent: "New", reading: "Being read", answered: "Answered", closed: "Finished" };

/** People who found, invented or know something. The list holds no content. Opening a report is written down, and the person sees the day. */
export function Credit({ path }: AdminProps) { return path[0] ? <Report id={path[0]} /> : <Queue />; }
function Queue() {
  const [show, set] = useState("open"), [page, go] = useState(1), l = useLoad<PageOf>(`/desk/credit?show=${show}&page=${page}`);
  return <><Head title="Finds and inventions" intro="Open a report only when you are going to handle it. The person can see on which days it was opened." /><Tabs label="Show" value={show} set={(v) => { set(v); go(1); }} items={{ open: "Waiting for us", all: "All" }} />
    <View from={l}>{(d) => d.items.length ? <><ul className="rows">{d.items.map((r) => <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-3.5"><span><strong>{KIND[r.kind]}</strong>{r.mineral && `, perhaps ${r.mineral}`}<span className="block text-soft">{r.ref}, {country(r.country_code)}, sent {day(r.sent_at)}</span></span><span className="flex flex-wrap items-center gap-2"><Badge tone={r.status === "sent" ? "info" : "plain"}>{STATE[r.status]}</Badge>{r.honour === "waiting" && <Badge tone="gold">Asks for public credit</Badge>}<Link className="btn btn-line btn-small" href={`/admin/credit/${r.id}`}>Open<span className="sr-only"> {r.ref}</span></Link></span></li>)}</ul><Pages d={d} go={go} /></> : <Empty title="Nothing is waiting" />}</View></>;
}
function Report({ id }: { id: string }) {
  const { api } = useApp(), base = `/desk/credit/${id}`, l = useLoad(base), send = useSend(l.reload);
  const see = (p: string) => async () => { const w = window.open("", "_blank"); try { const { url } = await api(`${base}/pictures/${p}`); if (w) { w.opener = null; w.location.href = url; } } catch (e) { w?.close(); throw e; } };
  return <><p className="mb-2"><Link className="link" href="/admin/credit">Finds and inventions</Link></p><View from={l}>{(r) => <><Head title={r.title} intro={`${KIND[r.kind]} from ${r.sender}, ${r.ref}`} />
    <div className="space-y-8"><Note tone="warn" title="Never promise">No money, no patent, no right to a mineral, and never that the person was the first. Point them to the office or adviser that can decide. If the report shows danger or a crime, speak to the compliance officer before you answer.</Note>
      {r.trade_words && <Note tone="bad" title="Read this one closely">The words look like something nobody may trade here ({words(r.trade_words).toLowerCase()}). It can be an honest find, or somebody who wants to sell.</Note>}
      <Facts items={[["Country", country(r.country_code)], ["Perhaps", r.mineral], ["Day", r.happened_on && day(r.happened_on)], ["Who helped", r.others], ["Exact place", r.place ?? (r.has_place ? "Kept private by the person" : null)], ["Patent or design", r.protection], ["Officials", r.told_officials && "Told by the person"]]} />
      <section><h2>What was written</h2><ol className="rows mt-2">{r.steps.map((s: Row) => <li key={s.step} className="py-3.5"><p className="flex flex-wrap gap-2"><strong>Step {s.step}</strong><span className="text-soft">{moment(s.made_at)}</span>{s.by_staff && <Badge tone="info">Our answer</Badge>}</p><p className="mt-1 max-w-3xl whitespace-pre-line">{s.body}</p></li>)}</ol></section>
      {!!r.pictures.length && <section><h2>Photos</h2><ul className="mt-2 flex flex-wrap gap-2">{r.pictures.map((p: Row) => <li key={p.id}><Act run={see(p.id)}>{p.about}</Act></li>)}</ul></section>}
      <FormButton className="btn btn-main" label="Answer" title={`Answer ${r.ref}`} fields={[{ name: "body", label: "Your answer", kind: "long", required: true, max: 8000, help: "It becomes a dated step in the report. Say which office, museum, university or adviser can help next." }, { name: "close", label: "This finishes the report", kind: "check" }]} submit="Send the answer" done="Sent." send={(v) => send("POST", `${base}/answer`, v)} />
      {r.honour && r.honour.status !== "withdrawn" && <section className="box"><h2>Public credit</h2><p className="mt-2 font-semibold">{r.honour.name}: {r.honour.title}</p><p className="my-3 max-w-3xl whitespace-pre-line">{r.honour.story}</p>{r.honour.checked && <p className="text-soft">We wrote: {r.honour.checked}</p>}
        {r.honour.status === "waiting" ? <><p className="mb-3">Look for an exact place, children’s names, other people’s work and claims of being the first.</p><div className="flex flex-wrap gap-2"><Decide yes="Show it" extra={[{ name: "checked", label: "What did you check?", kind: "long", required: true, max: 600, help: "The public reads this. Example: We saw three photos of the stove and spoke to the school." }]} send={(show, v) => send("POST", `${base}/honour`, { ...v, show })} /></div></>
          : r.honour.status === "shown" ? <FormButton className="btn btn-bad btn-small" label="Take it down" fields={[{ ...reason, help: "The person reads this." }]} send={(v) => send("POST", `${base}/honour`, { ...v, show: false })} /> : <Badge tone="warn">Sent back</Badge>}</section>}</div></>}</View></>;
}

const lands = AFRICA.map((c) => ({ value: c, label: country(c) })).sort((a, b) => a.label.localeCompare(b.label));
const long = (name: string, label: string, required = true): Field => ({ name, label, kind: "long", required, max: 1500 });
const texts: Field[] = [{ name: "name", label: "Name", required: true, max: 80 }, { name: "also", label: "Other names", max: 200 }, pick("kind", "Kind", MINERAL_KIND), long("looks", "What it looks like"), long("tell", "How to tell"), { name: "uses", label: "What it is used for", kind: "list", required: true }, long("mined", "How it is mined"), long("careful", "Be careful", false), { name: "active", label: "Show it to the public", kind: "check" }, reason];
const where: Field[] = [{ name: "place", label: "Place", required: true, max: 300 }, { name: "place_note", label: "Note", max: 300 }, { name: "source_url", label: "Source", kind: "url", required: true, help: "Starts with https://" }, reason];
/** The words and places of the guide. What the law says about finding and mining is under Trade rules. */
export function Minerals() {
  const l = useLoad<Row[]>("/desk/minerals"), send = useSend(l.reload);
  return <><Head title="Minerals guide" intro="Write only what a source says. The rules about finding and mining are under Trade rules, and the lessons are under Pages." /><View from={l}>{(d) => <ul className="rows">{d.map((m) => <li key={m.slug} className="py-3.5"><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="!text-[1.1rem]">{m.name} {!m.active && <Badge>Hidden</Badge>}</h2><FormButton label="Change the words" title={m.name} wide fields={texts} start={m} done="Saved." send={(v) => send("PUT", `/desk/minerals/${m.slug}`, { ...v, also: v.also ?? "", careful: v.careful ?? "" })} /></div>
    <details><summary className="inline-block py-1.5 text-blue">Places ({m.places.length})</summary><ul className="rows">{m.places.map((p: Row) => <li key={p.country_code} className="flex flex-wrap items-center justify-between gap-3 py-2.5"><span className="min-w-0 flex-1 basis-60"><strong>{country(p.country_code)}</strong>: {p.place} <Out href={p.source_url}>Source</Out></span><span className="flex gap-2"><FormButton label="Change" title={`${m.name}, ${country(p.country_code)}`} fields={where} start={{ ...p, place_note: p.note, note: "" }} done="Saved." send={(v) => send("PUT", `/desk/minerals/${m.slug}/places/${p.country_code}`, { ...v, place_note: v.place_note ?? "" })} /><FormButton className="btn btn-bad btn-small" label="Remove" title={`Remove ${country(p.country_code)}`} fields={[reason]} send={(v) => send("DELETE", `/desk/minerals/${m.slug}/places/${p.country_code}?note=${encodeURIComponent(v.note)}`)} /></span></li>)}</ul>
      <div className="mt-2"><FormButton label="Add a country" title={`${m.name}: add a country`} fields={[{ name: "country", label: "Country", kind: "select", options: lands, required: true }, ...where]} done="Added." send={({ country: c, ...v }) => send("PUT", `/desk/minerals/${m.slug}/places/${c}`, { ...v, place_note: v.place_note ?? "" })} /></div></details></li>)}</ul>}</View></>;
}
