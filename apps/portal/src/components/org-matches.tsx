"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { countryName, currencyOf, day, DEAL_STAGE, GOAL, goalForm, MATCH_WHY, needAmount, needForm, plural, SEEN_BY, WHY_NOT, type Row } from "@afrivexis/shared";
import { Crud, FormButton, Head } from "@afrivexis/ui/area";
import { Act, useApp, useLoad, View } from "@afrivexis/ui/client";
import { Nation } from "@afrivexis/ui/flag";
import { Icon } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";
import { Level, price } from "@afrivexis/ui/lists";
import { Badge, Empty, Note } from "@afrivexis/ui/ui";
import type { OrgProps } from "./org";

const OFTEN = [{ value: "daily", label: "Once a day" }, { value: "weekly", label: "Once a week, on Monday" }, { value: "off", label: "Never" }];
const NEED_STATE: Record<string, { label: string; tone: "good" | "plain" | "warn" }> = { open: { label: "Open", tone: "good" }, met: { label: "Found", tone: "plain" }, closed: { label: "Closed", tone: "plain" }, ended: { label: "Ended", tone: "warn" } };

/** What a business needs and wants to achieve. The more it says, the better the matches. */
export function Needs({ org, o }: OrgProps) {
  const { api, meta } = useApp(), path = `/organisations/${org}`, l = useLoad(`${path}/needs`);
  return <><Head title="What we need" intro="Say what you are looking for. We compare it with what businesses in all of Africa offer, and tell you who fits and why."><Link className="btn btn-line" href={`/orgs/${org}/partners`}>Businesses that fit</Link></Head><View from={l}>{(d) => {
    const set = (id: string, state: string) => async () => { await api(`${path}/needs/${id}/state`, { method: "POST", body: { state } }); l.reload(); };
    return <><Crud wide title="Your needs" items={d.needs} fields={needForm} start={{ kind: "product", how_often: "once", country_code: o.country_code, visibility: "matches", currency: currencyOf(meta.countries, o.country_code) }} path={`${path}/needs`} reload={l.reload} can={d.can_edit} add="Add a need" empty="Add the first thing you need. It takes about a minute."
        row={(n) => <><p className="flex flex-wrap items-center gap-2 font-semibold">{n.title}<Badge tone={NEED_STATE[n.state].tone}>{NEED_STATE[n.state].label}</Badge>{n.visibility !== "matches" && <Badge>{SEEN_BY[n.visibility as keyof typeof SEEN_BY]}</Badge>}</p>
          <p className="flex flex-wrap items-center gap-x-3 text-soft"><Nation code={n.country_code} />{[needAmount(n), n.needed_by && `by ${day(n.needed_by)}`].filter(Boolean).join(" · ")}</p>
          {n.state === "open" && <p className="mt-1">{n.matches ? <Link className="link" href={`/orgs/${org}/partners?need=${n.id}`}>{plural(n.matches, "business fits", "businesses fit")}</Link> : <span className="text-soft">Nobody fits yet. We keep looking until {day(n.expires_on)}.</span>}</p>}</>}
        more={(n) => <div className="flex basis-full flex-wrap gap-2">{n.state === "open" ? <Act className="btn btn-line btn-small" done="Good. We stop looking." run={set(n.id, "met")}>We found it<span className="sr-only">: {n.title}</span></Act> : <Act className="btn btn-line btn-small" done="We are looking again." run={set(n.id, "open")}>We still need it<span className="sr-only">: {n.title}</span></Act>}</div>} />
      <section className="mb-10"><div className="mb-3 flex flex-wrap items-center justify-between gap-3"><div><h2>What you want to achieve</h2><p className="text-soft">We look at this when two businesses fit about equally well.</p></div>
        {d.can_edit_goals && <FormButton label={d.goals.length ? "Change" : "Choose goals"} title="What you want to achieve" fields={goalForm} start={{ goals: d.goals.map((g: Row) => g.goal), countries: [...new Set(d.goals.flatMap((g: Row) => g.countries))], note: d.goals[0]?.note }} done="Saved." send={async (v) => { await api(`${path}/goals`, { method: "PUT", body: { goals: (v.goals ?? []).map((goal: string) => ({ goal, countries: v.countries ?? [], note: v.note ?? "" })) } }); l.reload(); }} />}</div>
        {d.goals.length ? <ul className="flex flex-wrap gap-2">{d.goals.map((g: Row) => <li key={g.goal}><Badge tone="info">{GOAL[g.goal as keyof typeof GOAL]}{g.countries.length ? `: ${g.countries.length > 3 ? plural(g.countries.length, "country", "countries") : g.countries.map(countryName).join(", ")}` : ""}</Badge></li>)}</ul> : <p className="text-soft">Nothing chosen yet.</p>}</section>
      {d.can_edit_goals && <section><div className="flex flex-wrap items-center justify-between gap-3"><div><h2>Messages about new matches</h2><p className="text-soft">{OFTEN.find((x) => x.value === d.how_often)?.label}. Never more than one message a day.</p></div><FormButton label="Change how often" fields={[{ name: "how_often", label: "How often", kind: "select", required: true, options: OFTEN }]} start={d} done="Saved." send={async (v) => { await api(`${path}/match-settings`, { method: "PUT", body: v }); l.reload(); }} /></div></section>}</>; }}</View></>;
}

const SIDES = [["buyer", "They offer what we need"], ["seller", "They need what we offer"]] as const, VIEWS = [["open", "All"], ["new", "New"], ["saved", "Saved"], ["dismissed", "Not for us"]] as const;
/** Businesses that fit, with the reasons. Nothing private is shared before both sides agree to talk. */
export function Partners({ org, o }: OrgProps) {
  const [need, setNeed] = useState(() => typeof location === "undefined" ? null : new URLSearchParams(location.search).get("need"));
  const [chosen, setSide] = useState(need ? "buyer" : "auto"), [view, setView] = useState("open"), [page, setPage] = useState(1);
  const l = useLoad(`/organisations/${org}/matches?side=${chosen}&view=${view}&page=${page}${need ? `&need=${need}` : ""}`), side: string | undefined = chosen === "auto" ? l.data?.side : chosen, pick = (f: () => void) => () => { f(); setPage(1); };
  const pill = (on: boolean) => `btn btn-small ${on ? "btn-main" : "btn-line"}`;
  return <><Head title="Businesses that fit" intro="Found by our own rules, from what both sides wrote. Nobody can pay to be here."><Link className="btn btn-line" href={`/orgs/${org}/needs`}>What we need</Link></Head>
    <div role="group" aria-label="Which side" className="mb-3 flex flex-wrap gap-2">{SIDES.map(([k, label]) => <button key={k} type="button" className={pill(side === k)} aria-pressed={side === k} onClick={pick(() => { setSide(k); setNeed(null); })}>{label}</button>)}</div>
    <div role="group" aria-label="Show" className="mb-5 flex flex-wrap gap-2">{VIEWS.map(([k, label]) => <button key={k} type="button" className={pill(view === k)} aria-pressed={view === k} onClick={pick(() => { setView(k); if (side) setSide(side); })}>{label}</button>)}{need && <button type="button" className="btn btn-line btn-small" onClick={pick(() => setNeed(null))}>Show all needs</button>}</div>
    <View from={l}>{(d) => d.items.length ? <><ul className="space-y-4">{d.items.map((m: Row) => <MatchCard key={m.id} m={m} org={org} home={o.country_code} reload={l.reload} />)}</ul>
      <div className="mt-5 flex gap-2">{page > 1 && <button type="button" className="btn btn-line btn-small" onClick={() => setPage(page - 1)}>Back</button>}{page * d.size < d.total && <button type="button" className="btn btn-line btn-small" onClick={() => { setSide(d.side); setPage(page + 1); }}>More</button>}</div></>
      : view !== "open" ? <Empty title="Nothing here" /> : side === "buyer" ? <Empty title="Nobody fits yet"><p>Say what you need, and we keep looking.</p><Link className="btn btn-main mt-3" href={`/orgs/${org}/needs`}>Add what you need</Link></Empty> : <Empty title="Nobody needs this yet"><p>Show what you sell and the countries you deliver to. We tell you when a buyer fits.</p><Link className="btn btn-main mt-3" href={o.international ? `/orgs/${org}/selling` : `/orgs/${org}/company#offerings`}>Add what you offer</Link></Empty>}</View></>;
}

const SIGN: Record<string, [icon: string, tone: string, words: string]> = { yes: ["checkmark-circle-outline", "text-good", "Fits"], partly: ["alert-circle-outline", "text-warn", "Fits partly"], unknown: ["bulb-outline", "text-soft", "To ask"] };
/** Writes a need that somebody already described elsewhere, checks it with the person, and shows who fits. */
export function AskFor({ org, label, title, start }: { org: string; label: string; title: string; start: Row }) {
  const { api, me, meta } = useApp(), router = useRouter();
  return <FormButton wide label={label} title={title} fields={needForm} submit="Look for them" done="Saved. We are looking." start={{ how_often: "once", visibility: "matches", currency: currencyOf(meta.countries, me?.organisations.find((x: Row) => x.id === org)?.country_code), ...start }} send={async (v) => { const n = await api(`/organisations/${org}/needs`, { method: "POST", body: v }); router.push(`/orgs/${org}/partners?need=${n.id}`); }} />;
}
function MatchCard({ m, org, home, reload }: { m: Row; org: string; home: string; reload: () => void }) {
  const { api } = useApp(), buyer = m.side === "buyer", c = m.connection, state = (s: string) => api(`/matches/${m.id}/state`, { method: "POST", body: { organisation_id: org, state: s } });
  return <li className="card"><div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><h2 className="!text-[1.15rem]">{m.other.slug ? <Link className="hover:underline" href={`/companies/${m.other.slug}`}>{m.other.name}</Link> : m.other.name}</h2><p className="mt-1 flex flex-wrap items-center gap-2"><Nation code={m.other.country_code} /><Level level={m.other.verification_level} /></p></div>
      <div className="flex flex-wrap gap-2">{m.state === "new" && <Badge tone="gold">New</Badge>}<Badge tone={m.closeness === "close" ? "good" : "info"}>{m.closeness === "close" ? "Fits well" : "Worth a look"}</Badge></div></div>
    {m.other.caution && <div className="mt-3"><Note tone="bad" title="Be careful with this business">{m.other.caution}</Note></div>}
    <dl className="mt-3 grid gap-3 sm:grid-cols-2"><div><dt className="text-soft">{buyer ? "You need" : "They need"}</dt><dd className="font-semibold">{m.need.title}</dd><dd className="text-soft">{[needAmount(m.need), `in ${countryName(m.need.country_code)}`, m.need.needed_by && `by ${day(m.need.needed_by)}`].filter(Boolean).join(" · ")}</dd></div><div><dt className="text-soft">{buyer ? "They offer" : "You offer"}</dt><dd className="font-semibold">{m.offer.name}</dd><dd className="text-soft">{price(m.offer)}</dd></div></dl>
    <ul className="mt-4 space-y-1.5" aria-label="Why it fits">{m.reasons.map((r: Row) => <li key={r.what} className="flex gap-2"><span className={SIGN[r.fits][1]}><Icon name={SIGN[r.fits][0]} className="mt-0.5 size-5" /></span><span><span className="sr-only">{SIGN[r.fits][2]}: </span>{r.text} <span className="text-[.925rem] text-soft">{MATCH_WHY[r.label as keyof typeof MATCH_WHY]}</span></span></li>)}</ul>
    <div className="mt-4 flex flex-wrap items-center gap-2">{c ? c.status === "accepted" ? <Link className="btn btn-main btn-small" href="/messages">Messages</Link> : c.incoming ? <Link className="btn btn-main btn-small" href={`/orgs/${org}/connections`}>They wrote to you. Answer</Link> : <Badge tone="info">Asked. Waiting for their answer</Badge>
      : <FormButton className="btn btn-main btn-small" label="Ask to talk" title={`Write to ${m.other.name}`} submit="Send" done="Sent. We tell you when they answer." note={<p className="text-soft">They see your business name and this message. Messages open when they accept. Never pay a stranger before you have checked them.</p>} fields={[{ name: "message", label: "Your message", kind: "long", required: true, max: 2000 }]} start={{ message: buyer ? `We need ${m.need.title}${needAmount(m.need) ? `, ${needAmount(m.need)}` : ""}, in ${countryName(m.need.country_code)}. Can you supply it?` : `You are looking for ${m.need.title}. We offer ${m.offer.name}. Shall we talk?` }} send={async (v) => { await api(`/matches/${m.id}/connect`, { method: "POST", body: { ...v, organisation_id: org } }); reload(); }} />}
      {m.need.kind === "product" && m.other.country_code !== home && <AskFor org={org} label="Find transport" title="Who can carry it?" start={{ kind: "transport", title: `Transport for ${m.offer.name}`.slice(0, 200), from_country: buyer ? m.other.country_code : home, country_code: m.need.country_code, amount: m.need.amount == null ? null : String(m.need.amount), unit: m.need.unit, needed_by: m.need.needed_by }} />}
      {m.state === "dismissed" ? <Act className="btn btn-line btn-small" run={async () => { await state("saved"); reload(); }}>Bring it back</Act> : <>{m.state !== "saved" && <Act className="btn btn-line btn-small" run={async () => { await state("saved"); reload(); }}>Save</Act>}
        <FormButton label="Not for us" title="Why does it not fit?" submit="Remove it" done="Removed. Thank you, this helps us to do better." fields={[{ name: "reason", label: "Reason", kind: "select", required: true, options: Object.entries(WHY_NOT).map(([value, label]) => ({ value, label })) }, { name: "note", label: "Anything else", kind: "long", max: 1000 }]} send={async (v) => { await api(`/matches/${m.id}/feedback`, { method: "PUT", body: { ...v, organisation_id: org, helpful: false } }); await state("dismissed"); reload(); }} /></>}
      <Act className="btn btn-line btn-small" done="Blocked. They are not told." confirm={{ title: `Block ${m.other.name}?`, text: "You no longer see each other as a match, and they can’t send you a request. They are not told.", yes: "Block" }} run={async () => { await api(`/organisations/${org}/blocks/${m.other.id}`, { method: "PUT" }); reload(); }}>Block</Act></div></li>;
}

/** The step of a deal, kept for this side only. */
export function DealStep({ org, id, deal, reload }: { org: string; id: string; deal?: Row; reload: () => void }) {
  const { api } = useApp();
  return <FormButton label={`Step: ${DEAL_STAGE[(deal?.stage ?? "contacted") as keyof typeof DEAL_STAGE]}`} title="How far are you?" note={<p className="text-soft">Only your team sees this.</p>} start={deal} done="Saved." fields={[{ name: "stage", label: "Step", kind: "select", required: true, options: Object.entries(DEAL_STAGE).map(([value, label]) => ({ value, label })) }, { name: "next_step_on", label: "Next step on", kind: "date" }, { name: "note", label: "Note for your team", kind: "long", max: 2000 }]} send={async (v) => { await api(`/organisations/${org}/deals/${id}`, { method: "PUT", body: { ...v, note: v.note ?? "" } }); reload(); }} />;
}
