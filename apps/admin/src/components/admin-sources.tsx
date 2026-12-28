"use client";
import { useState } from "react";
import { CATEGORY, countryName, day, moment, opts, plural, words, type Field, type PageOf, type Row } from "@afrivexis/shared";
import { FormButton, Head } from "@afrivexis/ui/area";
import { Stat } from "@afrivexis/ui/charts";
import { Act, useLoad, View } from "@afrivexis/ui/client";
import Link from "@afrivexis/ui/link";
import { Badge, Empty, Facts, Note, Out } from "@afrivexis/ui/ui";
import { Pages, pick, say, Table, Tabs, useSend } from "./admin";

const sourceForm: Field[] = [
  { name: "code", label: "Short code", required: true, help: "Small letters, for example ke_ppip." },
  { name: "name", label: "Name", required: true },
  pick("authority_type", "Kind of body", say("government", "multilateral", "development_bank", "ngo", "corporate", "chamber", "academic", "media", "member")),
  { name: "country_code", label: "Country", kind: "country" },
  { name: "url", label: "Website", kind: "url", required: true },
  { name: "data_categories", label: "What it publishes", kind: "many", options: opts(CATEGORY) },
  pick("access_method", "How we get it", say("manual", "api", "bulk_file", "feed")),
  { name: "licence", label: "Licence or terms", kind: "long" },
  { name: "licence_url", label: "Link to the terms", kind: "url" },
  { name: "attribution", label: "Credit line shown to the public" },
  pick("permission_status", "May we reuse it?", say("to_review", "allowed", "allowed_with_attribution", "manual_only", "not_allowed")),
  pick("reliability", "How reliable", say("high", "medium", "low", "unknown")),
  pick("import_as", "Imported records start as", say("under_review", "unverified_lead")),
  { name: "import_enabled", label: "Import automatically", kind: "check", help: "Only for sources with a working importer and permission." },
  { name: "rate_limit_note", label: "Limits on use" },
  { name: "known_gaps", label: "What it does not cover", kind: "long" },
  { name: "data_owner", label: "Contact at the source" },
  { name: "last_reviewed_on", label: "Terms last read on", kind: "date" },
  { name: "notes", label: "Notes", kind: "long" },
];
const STATE: Record<string, [string, "good" | "warn" | "bad" | "info"]> = {
  confirmed: ["Confirmed", "good"], waiting: ["Waiting to be confirmed", "warn"], due: ["Confirm it again", "warn"], refused: ["Refused", "bad"], unknown: ["Nobody added it", "warn"],
};
/** What we show, and the desk where it is corrected. */
const KIND: Record<string, [one: string, many: string, desk?: (item: string) => string]> = {
  opportunity: ["opportunity", "opportunities", (i) => `/admin/opportunities/${i}`], headline: ["headline", "headlines", () => "/admin/feed"], story: ["merchant story", "merchant stories", () => "/admin/stories"], guide: ["guide", "guides", () => "/admin/content"],
  trade_area: ["trade agreement", "trade agreements", () => "/admin/trade"], trade_member: ["trade agreement member", "trade agreement members", () => "/admin/trade"], trade_rule: ["trade rule", "trade rules", () => "/admin/trade"],
  industry_fact: ["industry fact", "industry facts", () => "/admin/industry-facts"], gap_fact: ["fact about a gap", "facts about gaps", () => "/admin/gaps"], mineral: ["mineral", "minerals", () => "/admin/minerals"], mineral_place: ["mine or place", "mines and places", () => "/admin/minerals"], country_figure: ["country figure", "country figures"],
};
const kinds = (l: string[]) => l.map((k) => KIND[k]?.[1] ?? words(k)).join(", ");
const why: Field = { name: "note", label: "What did you find?", kind: "long", required: true, help: "Kept with the decision." };
const confirmForm: Field[] = [
  { name: "official", label: "I opened the website, and it belongs to this body", kind: "check", required: true },
  { name: "evidence_url", label: "The page that shows who runs it", kind: "url", required: true, help: "For example its About page, or a government page that links to it." },
  { name: "terms_read", label: "I read its terms, and what they allow is recorded here", kind: "check", required: true },
  { name: "compared", label: "I compared something we show, or will show, with the original", kind: "check", required: true },
  { name: "months", label: "Confirm it again after", kind: "select", required: true, options: opts({ "3": "3 months", "6": "6 months", "12": "12 months" }) }, why,
];

/** Where everything we publish comes from. A person confirms each source, and the record says who, when and how. */
export function Sources() {
  const l = useLoad("/research/register"), send = useSend(l.reload), [tab, show] = useState("sources");
  const add = (v: Row) => send("POST", "/research/sources", v);
  return <><Head title="Sources" intro="Where everything we publish comes from. Confirm each source, so that people can trust what they read here.">{l.data?.can_edit && <FormButton wide className="btn btn-main" label="Add a source" fields={sourceForm} start={{ access_method: "manual", permission_status: "to_review", reliability: "unknown", import_as: "under_review" }} send={add} />}</Head>
    <View from={l}>{(d) => { const n = d.numbers; return <>
      <dl className="mb-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><Stat label="Confirmed sources" value={n.confirmed} note={`Of ${plural(d.sources.length, "source")}`} /><Stat label="Waiting for you" value={n.waiting + n.due} note={n.due ? `${n.due} must be confirmed again` : "New or changed sources"} tone={n.due ? "bad" : "plain"} />
        <Stat label="Shown from a confirmed source" value={`${n.live_confirmed} of ${n.live}`} note="Facts and notices with a link" /><Stat label="Read again" value={n.late} note="Past the date for a new check" tone={n.late ? "bad" : "plain"} /></dl>
      <section className="card mb-6 flex flex-wrap items-center justify-between gap-4 !p-5"><div className="max-w-2xl"><h2 className="!text-[1.1rem]">Only publish from confirmed sources: {d.only_confirmed ? "on" : "off"}</h2><p className="mt-1 text-soft">{d.only_confirmed ? "Notices, news and imports from any other source stay closed until someone confirms it." : "A source that nobody confirmed can still be used. Confirm the ones you need first, then switch this on. A refused source is always closed."}</p></div>
        {d.can_confirm && <FormButton label={d.only_confirmed ? "Switch off" : "Switch on"} title="Rule for sources" fields={[{ name: "note", label: "Reason", kind: "long", required: true, help: "Kept in the audit record." }]} note={<p>{d.only_confirmed ? "Staff can then publish from sources that nobody confirmed." : `From then on, only the ${plural(n.confirmed, "confirmed source")} can be used for something new. What is on the website stays.`}</p>} send={(v) => send("PUT", "/research/register/rule", { ...v, only_confirmed: !d.only_confirmed })} />}</section>
      <Tabs label="Show" value={tab} set={show} items={{ sources: `Sources (${d.sources.length})`, unknown: `Websites nobody added (${d.unknown.length})`, late: `Read again (${n.late})` }} />
      {tab === "sources" && (d.sources.length ? <ul className="space-y-4">{d.sources.map((s: Row) => <Source key={s.id} s={s} d={d} send={send} />)}</ul> : <Empty title="No sources yet" />)}
      {tab === "unknown" && <Unknown d={d} send={send} add={add} />}
      {tab === "late" && <Items query="late=true" empty="Every fact was checked in time." />}</>; }}</View></>;
}

type Send = ReturnType<typeof useSend>;
function Source({ s, d, send }: { s: Row; d: Row; send: Send }) {
  const [open, set] = useState(""), [label, tone] = STATE[s.state], at = `/research/register/${s.id}`, toggle = (x: string) => set(open === x ? "" : x);
  return <li className="card !p-5"><div className="flex flex-wrap items-start justify-between gap-4"><div className="min-w-0 max-w-3xl flex-1 basis-72">
    <h2 className="flex flex-wrap items-center gap-2 !text-[1.1rem]">{s.name}<Badge tone={tone}>{label}</Badge>{s.import_enabled && <Badge tone="info">Read automatically</Badge>}</h2>
    <p className="mt-1 text-soft">{[words(s.authority_type), s.country_code ? countryName(s.country_code) : "Several countries", s.confirmed_at && `confirmed by ${s.confirmed_by ?? "a former colleague"} on ${day(s.confirmed_at)}, again before ${day(s.confirm_again_on)}`].filter(Boolean).join(", ")}</p>
    <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1">{s.sites.map((h: string) => <li key={h} className="flex items-center gap-2"><Out href={`https://${h}`}>{h}</Out>{d.can_edit && <Act className="link text-[.9rem]" confirm={{ title: `Remove ${h}?`, text: "What we show from this website then has no source.", yes: "Remove" }} run={() => send("DELETE", `${at}/sites/${h}`)}>Remove<span className="sr-only"> {h}</span></Act>}</li>)}{!s.sites.length && <li className="text-bad">No website yet</li>}</ul>
    <p className="mt-2">{s.live ? <>On the website now: {s.live} ({kinds(s.kinds)})</> : "Nothing on the website comes from here."}</p>
    {["to_review", "not_allowed"].includes(s.permission_status) && <p className="mt-1 text-bad">{s.permission_status === "to_review" ? "Its terms are not read yet." : "Its terms do not allow us to reuse it."}</p>}</div>
    {d.can_confirm && <div className="flex flex-wrap gap-2">{s.state !== "confirmed" && <FormButton className="btn btn-main btn-small" label={s.state === "due" ? "Confirm again" : "Confirm"} title={`Confirm ${s.name}`} fields={confirmForm} start={{ months: "6", evidence_url: s.licence_url }} done="Confirmed." send={(v) => send("POST", `${at}/decide`, { ...v, months: Number(v.months), decision: "confirmed" })} />}
      {s.state !== "refused" && <FormButton className="btn btn-bad btn-small" label="Refuse" title={`Refuse ${s.name}`} note={<Note tone="warn">Nothing new is published from it, and automatic reading stops.</Note>} fields={[{ name: "hold", label: "Also take its open opportunities off the website until someone looks at them", kind: "check" }, why]} done="Refused." send={(v) => send("POST", `${at}/decide`, { ...v, decision: "refused" })} />}</div>}</div>
    <div className="mt-4 flex flex-wrap gap-2 border-t border-line pt-3"><button type="button" className="btn btn-line btn-small" aria-expanded={open === "items"} onClick={() => toggle("items")}>What we show</button><button type="button" className="btn btn-line btn-small" aria-expanded={open === "past"} onClick={() => toggle("past")}>Details and history</button>
      {d.can_edit && <><FormButton label="Add a website" title={`Another website of ${s.name}`} fields={[{ name: "host", label: "Address", required: true, placeholder: "data.example.org" }]} note={s.state === "confirmed" && <Note>The source must then be confirmed again.</Note>} send={(v) => send("POST", `${at}/sites`, v)} /><FormButton wide label="Edit" title={`Edit ${s.name}`} fields={sourceForm} start={s} send={(v) => send("PUT", `/research/sources/${s.id}`, v)} />
        {s.importer && s.import_enabled && <Act className="btn btn-line btn-small" done="The import finished." run={() => send("POST", `/research/sources/${s.id}/run`)}>Import now</Act>}</>}</div>
    {open === "items" && <div className="mt-4"><Items query={`source=${s.id}`} empty="We show nothing from this source yet." /></div>}{open === "past" && <Past s={s} runs={!!s.importer && d.can_edit} />}</li>;
}

/** Everything about one source: its terms, each decision, and each automatic reading. */
function Past({ s, runs }: { s: Row; runs: boolean }) {
  const c = useLoad<Row[]>(`/research/register/${s.id}/checks`), r = useLoad(runs ? `/research/sources/${s.id}/runs` : null);
  return <div className="mt-4 space-y-5"><Facts items={[["May we reuse it?", words(s.permission_status)], ["Terms", s.licence], ["Credit line", s.attribution], ["How we get it", words(s.access_method)], ["How reliable", words(s.reliability)], ["What it does not cover", s.known_gaps], ["Added by", s.added_by], ["Notes", s.notes]].filter(([, v]) => v) as [string, string][]} />
    <section><h3>Decisions</h3><View from={c}>{(l) => l.length ? <ul className="rows mt-2">{l.map((x) => <li key={x.id} className="py-3"><p className="font-medium">{x.decision === "waiting" ? "Must be confirmed again" : words(x.decision)}, {x.by ?? "System"}, {moment(x.created_at)}</p><p>{x.note}</p>{x.evidence_url && <Out href={x.evidence_url}>The page they used</Out>}</li>)}</ul> : <p className="text-soft">Nobody has decided about this source yet.</p>}</View></section>
    {runs && <section><h3>Automatic reading</h3><View from={r}>{(x) => x.runs.length ? <Table head={["Started", "Result", "Read", "New", "Updated", "Same", "Failed"]}>{x.runs.map((y: Row) => <tr key={y.id}><td>{moment(y.started_at)}</td><td>{words(y.status)}{y.error && <span className="block text-bad">{y.error}</span>}</td><td>{y.fetched}</td><td>{y.created}</td><td>{y.updated}</td><td>{y.duplicates}</td><td>{y.failed}</td></tr>)}</Table> : <p className="text-soft">It was never read automatically.</p>}</View></section>}</div>;
}

/** Websites we cite that belong to no source yet. */
function Unknown({ d, send, add }: { d: Row; send: Send; add: (v: Row) => Promise<unknown> }) {
  const [open, set] = useState(""), belongs: Field = { name: "source", label: "Source", kind: "select", required: true, options: d.sources.map((s: Row) => ({ value: s.id, label: s.name })) };
  if (!d.unknown.length) return <Empty title="Every website we cite belongs to a source" />;
  return <><p className="mb-3 max-w-2xl text-soft">We already link to these websites. Add each one as a source, or give it to a source you have. Then confirm it.</p><ul className="rows">{d.unknown.map((h: Row) => <li key={h.host} className="py-4"><div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0 flex-1 basis-64"><p className="font-semibold"><Out href={`https://${h.host}`}>{h.host}</Out></p><p className="text-soft">{h.live} on the website now ({kinds(h.kinds)})</p></div>
    <div className="flex flex-wrap gap-2"><button type="button" className="btn btn-line btn-small" aria-expanded={open === h.host} onClick={() => set(open === h.host ? "" : h.host)}>What we show<span className="sr-only"> from {h.host}</span></button>
      {d.can_edit && <><FormButton wide className="btn btn-main btn-small" label="Add as a source" title={`Add ${h.host}`} fields={sourceForm} start={{ code: h.host.replace(/[^a-z0-9]+/g, "_"), url: `https://${h.host}/`, access_method: "manual", permission_status: "to_review", reliability: "unknown", import_as: "under_review" }} send={add} /><FormButton label="Belongs to…" title={`Who runs ${h.host}?`} fields={[belongs]} send={(v) => send("POST", `/research/register/${v.source}/sites`, { host: h.host })} /></>}</div></div>
    {open === h.host && <div className="mt-3"><Items query={`host=${h.host}`} empty="Nothing." /></div>}</li>)}</ul></>;
}

function Items({ query, empty }: { query: string; empty: string }) {
  const [page, go] = useState(1), l = useLoad<PageOf>(`/research/register/items?${query}&size=20&page=${page}`);
  return <View from={l}>{(d) => d.items.length ? <><Table head={["What", "Kind", "Original", "Checked", "Check again"]}>{d.items.map((x) => { const k = KIND[x.kind], late = x.again_on && x.live && new Date(x.again_on) <= new Date(); return <tr key={x.kind + x.item + x.url}><td className="min-w-56">{k?.[2] ? <Link className="font-medium hover:underline" href={k[2](x.item)}>{x.title}</Link> : x.title}{!x.live && <> <Badge>Not on the website</Badge></>}</td><td>{k?.[0] ?? words(x.kind)}</td><td><Out href={x.url}>{x.host}</Out></td><td className="whitespace-nowrap">{x.checked_on ? day(x.checked_on) : "Not recorded"}</td><td className={`whitespace-nowrap ${late ? "font-semibold text-bad" : ""}`}>{x.again_on ? day(x.again_on) : ""}</td></tr>; })}</Table><Pages d={d} go={go} /></> : <Empty title={empty} />}</View>;
}
