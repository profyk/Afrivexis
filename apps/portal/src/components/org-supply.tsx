"use client";
import { useState } from "react";
import { ApiError, countryName, day, FIRST_JOB, JOB_WORDS, NEED_UNIT, planBody, planCompanies, planItems, planMessage, plural, projectForm, type PlanItem, type Row } from "@afrivexis/shared";
import { FormButton, Head } from "@afrivexis/ui/area";
import { Act, useAct, useApp, useLoad, View } from "@afrivexis/ui/client";
import { Nation } from "@afrivexis/ui/flag";
import { Form } from "@afrivexis/ui/form";
import Link from "@afrivexis/ui/link";
import { Abroad, Level } from "@afrivexis/ui/lists";
import { Badge, Empty, Note } from "@afrivexis/ui/ui";
import type { OrgProps } from "./org";

/** From one sentence to everything a job needs, and from there to the companies that have it. The job can be won here or anywhere else. */
export function Supply({ org, o, can }: OrgProps) {
  const [name, setName] = useState(() => typeof location === "undefined" ? null : new URLSearchParams(location.search).get("project"));
  const open = (x: string | null) => { setName(x); history.replaceState(null, "", x ? `?project=${encodeURIComponent(x)}` : location.pathname); };
  return name ? <Project org={org} name={name} back={() => open(null)} can={can} /> : <Start org={org} o={o} open={open} may={can("company.edit") || can("rfq.manage")} />;
}

const FirstJob = () => <details className="box mt-8"><summary className="cursor-pointer py-1 font-semibold">Is this your first big job? Read this first</summary><ol className="rows mt-3">{FIRST_JOB.map((x) => <li key={x.title} className="py-3"><strong className="block">{x.title}</strong>{x.text}</li>)}</ol><p className="mt-3 text-soft">This is general advice. Your contract and the law of the country decide.</p></details>;

function Start({ org, o, open, may }: { org: string; o: Row; open: (x: string) => void; may: boolean }) {
  const { api } = useApp(), { act, busy } = useAct(), old = useLoad<Row[]>(`/organisations/${org}/supply`);
  const [text, setText] = useState(() => { try { return localStorage.getItem(JOB_WORDS) ?? ""; } catch { return ""; } }), [lists, setLists] = useState<Row[] | null>(null), [code, setCode] = useState<string | null>(null), [items, setItems] = useState<PlanItem[]>([]), [own, setOwn] = useState("");
  const pick = (c: string | null, all = lists) => { setCode(c); setItems(planItems(all?.find((x) => x.code === c))); };
  const change = (key: string, v: Partial<PlanItem>) => setItems((x) => x.map((i) => i.key === key ? { ...i, ...v } : i));
  const add = () => { const title = own.trim(); if (title.length < 3 || items.some((i) => i.title.toLowerCase() === title.toLowerCase())) return; setItems((x) => [...x, { key: `own${title}`, group: "Added by you", title, kind: "product", unit: "each", on: true, amount: "" }]); setOwn(""); };
  const groups = [...new Set(items.map((i) => i.group))], chosen = planBody(items).length;
  return <><Head title="Plan a project" intro="Did you win a job, here or anywhere else? Tell us what you will do. We list what it usually needs, and show you companies that can supply it." />
    {may && <form onSubmit={(e) => { e.preventDefault(); void act(async () => { const d = await api(`/supply-lists?q=${encodeURIComponent(text.slice(0, 500))}`); setLists(d.lists); pick(d.best, d.lists); try { localStorage.removeItem(JOB_WORDS); } catch { /* nothing was kept */ } }); }}>
      <label className="block font-semibold" htmlFor="job">What will you do?</label><textarea id="job" className="field mt-1.5 min-h-24" maxLength={500} required value={text} onChange={(e) => setText(e.target.value)} placeholder="I won a tender to build a new road and need equipment and supplies" />
      <button className={`btn mt-3 ${lists ? "btn-line" : "btn-main"}`} disabled={busy || text.trim().length < 3}>{busy ? "Working…" : "Show what I need"}</button></form>}
    {lists && <section className="mt-8"><h2>What you need</h2>{!code && <div className="my-3"><Note title="Choose the kind of project">We could not tell from your words. You can also add your own things below.</Note></div>}
      <div role="group" aria-label="Kind of project" className="my-4 flex flex-wrap gap-2">{lists.map((x) => <button key={x.code} type="button" className={`btn btn-small ${x.code === code ? "btn-main" : "btn-line"}`} aria-pressed={x.code === code} onClick={() => pick(x.code)}>{x.title}</button>)}</div>
      <p className="mb-4 max-w-[42rem] text-soft">A starting list. Untick what you don’t need. Take the amounts from your plans or your engineer, or leave them open.</p>
      {groups.map((g) => <fieldset key={g} className="mb-6"><legend className="font-head mb-1 text-[1.1rem] font-semibold">{g}</legend><ul className="rows">{items.filter((i) => i.group === g).map((i) => <li key={i.key} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-2.5">
        <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" className="size-5 shrink-0 accent-tick" checked={i.on} onChange={(e) => change(i.key, { on: e.target.checked })} />{i.title}</label>
        {i.on && <div className="flex flex-wrap items-center gap-2">{i.can_hire && <select aria-label={`Buy or hire: ${i.title}`} className="field !w-auto" value={i.hire ? "hire" : "buy"} onChange={(e) => change(i.key, { hire: e.target.value === "hire" })}><option value="buy">Buy</option><option value="hire">Hire</option></select>}
          {i.unit && <><input aria-label={`Amount: ${i.title}`} className="field !w-28" inputMode="decimal" placeholder="Amount" value={i.amount} onChange={(e) => change(i.key, { amount: e.target.value.replace(/[^\d.,]/g, "") })} /><span className="w-16 text-soft">{NEED_UNIT[i.unit][1]}</span></>}</div>}</li>)}</ul></fieldset>)}
      <div className="mb-8 flex flex-wrap items-end gap-2"><div className="min-w-0 flex-1"><label className="block font-semibold" htmlFor="own">Something else</label><input id="own" className="field mt-1.5" maxLength={200} value={own} onChange={(e) => setOwn(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} /></div><button type="button" className="btn btn-line" onClick={add}>Add</button></div>
      <h2 className="mb-3">Where and when</h2><Form fields={projectForm} start={{ country_code: o.country_code, look: "abroad" }} submit={chosen ? `Find companies for ${plural(chosen, "thing")}` : "Choose at least one thing"} done="Saved. We are looking." send={async (v) => { if (!chosen) throw new ApiError(422, "invalid", "Choose at least one thing.", {}); const d = await api(`/organisations/${org}/supply`, { method: "POST", body: { ...v, items: planBody(items) } }); open(d.project); }} /></section>}
    <FirstJob />
    <View from={old}>{(d) => d.length ? <section className="mt-10"><h2>Your projects</h2><ul className="rows mt-2">{d.map((p) => <li key={p.project} className="flex flex-wrap items-center justify-between gap-3 py-3"><div><p className="font-semibold">{p.project}</p><p className="flex flex-wrap items-center gap-x-3 text-soft"><Nation code={p.country_code} />{`${p.met} of ${plural(p.items, "thing")} found`}</p></div><button type="button" className="btn btn-line btn-small" onClick={() => open(p.project)}>Open<span className="sr-only">: {p.project}</span></button></li>)}</ul></section> : null}</View></>;
}

const AT_ONCE = 10;
function Project({ org, name, back, can }: { org: string; name: string; back: () => void; can: (p: string) => boolean }) {
  const { api } = useApp(), [abroad, setAbroad] = useState(false), l = useLoad(`/organisations/${org}/supply/project?name=${encodeURIComponent(name)}${abroad ? "&abroad=true" : ""}`), [picked, setPicked] = useState<Record<string, boolean>>({}), [failed, setFailed] = useState<string[]>([]);
  return <><Head title={name} intro="Companies that can supply what this project needs. They hear from you only when you ask."><button type="button" className="btn btn-line" onClick={l.reload}>Look again</button><button type="button" className="btn btn-line" onClick={back}>All projects</button></Head><View from={l}>{(d) => {
    const companies = planCompanies(d.items), free = companies.filter((c) => !c.connection), on = (c: typeof companies[number]) => picked[c.other.id] ?? (c.best && free.indexOf(c) < AT_ONCE), chosen = free.filter(on), open = d.items.filter((n: Row) => n.state === "open"), none = open.filter((n: Row) => !n.matches.length), place = d.items[0].place;
    return <>{!!failed.length && <div className="mb-6"><Note tone="warn" title="Some were not asked"><ul className="list-disc pl-5">{failed.map((x) => <li key={x}>{x}</li>)}</ul></Note></div>}
      <section><h2>Who can supply it</h2>{companies.length ? <><ul className="mt-4 space-y-4">{companies.map((c) => <li key={c.other.id} className="card"><div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 gap-3">{!c.connection && can("network.request") && <input type="checkbox" aria-label={`Ask ${c.other.name}`} className="mt-1 size-5 shrink-0 accent-tick" checked={on(c)} onChange={(e) => setPicked((x) => ({ ...x, [c.other.id]: e.target.checked }))} />}<div className="min-w-0"><h3>{c.other.slug ? <Link className="hover:underline" href={`/companies/${c.other.slug}`}>{c.other.name}</Link> : c.other.name}</h3>
          <p className="mt-1 flex flex-wrap items-center gap-2">{c.near === "abroad" ? <Abroad from={c.other.country_code} /> : <Nation code={c.other.country_code} />}{c.same_town && <Badge tone="good">In your town</Badge>}<Level level={c.other.verification_level} /></p></div></div>
        {c.connection && (c.connection.status === "accepted" ? <Link className="btn btn-main btn-small" href="/messages">Messages</Link> : c.connection.incoming ? <Link className="btn btn-main btn-small" href={`/orgs/${org}/connections`}>They wrote to you. Answer</Link> : <Badge tone="info">Asked. Waiting for their answer</Badge>)}</div>
        {c.other.caution && <div className="mt-3"><Note tone="bad" title="Be careful with this business">{c.other.caution}</Note></div>}
        <ul className="mt-3 space-y-1">{c.matches.map((m) => <li key={m.id} className="flex flex-wrap items-center gap-2"><span><strong>{m.need.title}</strong>: {m.offer.name}</span><Badge tone={m.closeness === "close" ? "good" : "info"}>{m.closeness === "close" ? "Fits well" : "Worth a look"}</Badge></li>)}</ul>
        {c.near === "abroad" && <p className="mt-3 text-soft">We checked the company, not the goods. Shipping, customs duty and VAT come on top.</p>}</li>)}</ul>
        {chosen.length > AT_ONCE && <p className="mt-4 text-warn">Ask at most {AT_ONCE} companies at once.</p>}
        {!!chosen.length && chosen.length <= AT_ONCE && <div className="mt-5"><FormButton className="btn btn-main" label={`Introduce us to ${plural(chosen.length, "company", "companies")}`} title="Ask to talk" submit={`Ask ${plural(chosen.length, "company", "companies")}`} note={<p className="text-soft">Each company sees your business name, what you need from it and your note. It does not see the project’s name or who else you asked. Messages open when it accepts.</p>} fields={[{ name: "note", label: "Your note", kind: "long", max: 500 }]} send={async (v) => {
          const bad: string[] = [];
          for (const c of chosen) try { await api(`/matches/${c.matches[0].id}/connect`, { method: "POST", body: { organisation_id: org, message: [planMessage(c.matches, place), v.note].filter(Boolean).join("\n\n") } }); } catch (e) { bad.push(`${c.other.name}: ${e instanceof Error ? e.message : "Something went wrong."}`); }
          setFailed(bad); setPicked({}); l.reload(); }} /></div>}</> : <Empty title="We are looking"><p>New companies can take a minute to appear. When somebody joins later who fits, we tell you.</p></Empty>}
        {!abroad && <button type="button" className="btn btn-line btn-small mt-5" onClick={() => setAbroad(true)}>Look abroad too</button>}</section>
      {!!none.length && !!companies.length && <section className="mt-10"><h2>Nobody fits yet</h2><p className="mt-1 text-soft">We keep looking until {day(none[0].expires_on)}.</p><ul className="mt-3 flex flex-wrap gap-2">{none.map((n: Row) => <li key={n.id}><Badge>{n.title}</Badge></li>)}</ul></section>}
      <section className="mt-10"><h2>Your list</h2><p className="mt-1 text-soft">In {place ? `${place}, ` : ""}{countryName(d.items[0].country_code)}</p><ul className="rows mt-2">{d.items.map((n: Row) => <li key={n.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5"><span>{n.title}{n.amount ? <span className="text-soft"> · {n.amount} {NEED_UNIT[n.unit][1]}</span> : null}</span>{n.state === "open" ? can("company.edit") || can("rfq.manage") ? <Act className="btn btn-line btn-small" done="Good. We stop looking." run={async () => { await api(`/organisations/${org}/needs/${n.id}/state`, { method: "POST", body: { state: "met" } }); l.reload(); }}>We found it<span className="sr-only">: {n.title}</span></Act> : null : <Badge tone="good">Found</Badge>}</li>)}</ul></section></>; }}</View><FirstJob /></>;
}
