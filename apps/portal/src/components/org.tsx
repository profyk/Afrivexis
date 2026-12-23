"use client";
import dynamic from "next/dynamic";
import Link from "@afrivexis/ui/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type ComponentType } from "react";
import { abroad, day, organisationForm, plural, words, type Row } from "@afrivexis/shared";
import { CATEGORIES } from "@/lib/merchants";
import { Area, FormButton, Gate, Head, type NavItem } from "@afrivexis/ui/area";
import { Act, Loading, useApp, useLoad, View } from "@afrivexis/ui/client";
import { Form } from "@afrivexis/ui/form";
import { Badge, Closing, Empty, Facts, Note, Out, PageHead } from "@afrivexis/ui/ui";

export type OrgProps = { org: string; o: Row; can: (p: string) => boolean; reload: () => void; path: string[] };
const load = (f: () => Promise<ComponentType<OrgProps>>) => dynamic(f, { loading: () => <Loading /> });
type Page = [slug: string, label: string, group: string, needs: string | null, feature: string | null, view: ComponentType<OrgProps>, show?: (o: Row) => boolean];
const institution = (o: Row) => o.kind === "institution", african = (o: Row) => !o.international;
const PAGES: Page[] = [
  ["matches", "Matches", "Find work", "opps.team", null, load(() => import("./org-work").then((m) => m.Matches))],
  ["saved", "Saved and alerts", "Find work", "opps.team", null, load(() => import("./org-work").then((m) => m.TeamSaved))],
  ["readiness", "Tender readiness", "Find work", "docs.read", "readiness", load(() => import("./org-work").then((m) => m.Readiness)), african],
  ["bids", "Bids", "Find work", "opps.team", "bids", load(() => import("./org-work").then((m) => m.Bids))],
  ["compliance", "Documents and dates", "Find work", "docs.read", "bids", load(() => import("./org-work").then((m) => m.Papers)), african],
  ["selling", "Sell to Africa", "Be found", "org.read", "international_sellers", load(() => import("./org-selling").then((m) => m.Selling)), (o) => o.international],
  ["company", "Company page", "Be found", "company.edit", "companies", load(() => import("./org-company").then((m) => m.CompanyPage))],
  ["verification", "Verification", "Be found", "org.read", "companies", load(() => import("./org-company").then((m) => m.VerificationPage))],
  ["connections", "Connections", "Be found", "network.request", "messaging", load(() => import("./org-company").then((m) => m.Connections))],
  ["rfqs", "Ask for quotations", "Buy and sell", "rfq.manage", "rfqs", load(() => import("./org-trade").then((m) => m.Rfqs)), (o) => o.buys],
  ["quotations", "Quotations we send", "Buy and sell", "quote.read", "rfqs", load(() => import("./org-trade").then((m) => m.Quotations)), (o) => o.supplies],
  ["projects", "Jobs won and given", "Buy and sell", "projects.read", "projects", load(() => import("./org-projects").then((m) => m.Projects))],
  ["investment", "Business case", "Buy and sell", "investment.manage", "investment", load(() => import("./org-invest").then((m) => m.CasePage)), (o) => !institution(o)],
  ["listings", "Share an opportunity", "Share", "opps.submit", "opportunities", load(() => import("./org-share").then((m) => m.Listings))],
  ["official", "Official notices", "Share", "opps.submit", "official_publishers", load(() => import("./org-share").then((m) => m.Official)), (o) => o.institution_type === "government" || !!o.publisher_until],
  ["campaigns", "Campaigns", "Share", "programme.manage", "campaigns", load(() => import("./org-share").then((m) => m.Campaigns)), institution],
  ["programmes", "Programmes", "Share", "programme.manage", "programmes", load(() => import("./org-share").then((m) => m.Programmes)), institution],
  ["events", "Events", "Share", "events.manage", "events", load(() => import("./org-share").then((m) => m.OrgEvents))],
  ["stories", "Tutorials and news", "Share", "company.edit", "stories", load(() => import("./org-stories").then((m) => m.Stories)), african],
  ["showcases", "Sites and finished work", "Share", "company.edit", "showcases", load(() => import("./org-showcases").then((m) => m.Showcases)), african],
  ["results", "Results", "Share", "org.read", "results", load(() => import("./org-share").then((m) => m.OrgResults)), african],
  ["team", "Team", "Settings", "members.read", null, load(() => import("./org-settings").then((m) => m.Team))],
  ["plan", "Plan", "Settings", "billing.read", null, load(() => import("./org-settings").then((m) => m.Plan))],
  ["integrations", "Connect systems", "Settings", "api.manage", "partner_api", load(() => import("./org-settings").then((m) => m.Integrations))],
  ["activity", "Activity", "Settings", "activity.read", null, load(() => import("./org-settings").then((m) => m.Activity))],
  ["settings", "Organisation settings", "Settings", "org.read", null, load(() => import("./org-settings").then((m) => m.Settings))],
];

export function OrgArea({ org, path }: { org: string; path: string[] }) { return <Gate>{() => <Inside org={org} path={path} />}</Gate>; }
function Inside({ org, path }: { org: string; path: string[] }) {
  const { meta, me } = useApp(), l = useLoad(`/organisations/${org}`);
  if (!l.data) return <div className="wrap py-10"><View from={l}>{() => null}</View></div>;
  const o = l.data, can = (p: string) => o.permissions.includes(p);
  const mine = PAGES.filter(([, , , need, feature, , show]) => (!need || can(need)) && (!feature || meta.features[feature]) && (!show || show(o)));
  const nav: NavItem[] = [{ href: `/orgs/${org}`, label: "Overview" }, ...mine.map(([s, label, group]) => ({ href: `/orgs/${org}/${s}`, label, group }))];
  const page = path[0] ? mine.find(([s]) => s === path[0]) : null, props = { org, o, can, reload: l.reload, path: path.slice(1) };
  const Body = page?.[5];
  return <Area title={o.name} nav={nav} top={me!.organisations.length > 1 && <Switch id={org} />}>
    {o.institution_status === "pending" && <div className="mb-6"><Note tone="warn" title="Institution not confirmed">You can use everything here. Your pages carry this label until our team confirms who you are.</Note></div>}
    {o.caution_note && <div className="mb-6"><Note tone="bad" title="A caution shows on your page">{o.caution_note} <Link className="link" href="/contact?topic=support">Ask for a review</Link></Note></div>}
    {o.status !== "active" && <div className="mb-6"><Note tone="bad" title={`This organisation is ${o.status}`} /></div>}
    {!path.length ? <Overview {...props} /> : Body ? <Body {...props} /> : <Empty title="You cannot open this page"><p>Your role does not include it, or it is not switched on.</p></Empty>}</Area>;
}
function Switch({ id }: { id: string }) { const { me } = useApp(), router = useRouter(); return <select aria-label="Switch organisation" className="field mb-3" value={id} onChange={(e) => router.push(`/orgs/${e.target.value}`)}>{me!.organisations.map((x: Row) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>; }

function Overview({ org, o, can }: OrgProps) {
  const { api, meta } = useApp(), f = meta.features;
  const company = useLoad(can("company.edit") && f.companies ? `/organisations/${org}/company` : null), bids = useLoad<Row[]>(can("opps.team") && f.bids ? `/organisations/${org}/bids` : null), ready = useLoad(can("docs.read") && f.readiness && !o.international ? `/organisations/${org}/readiness` : null), papers = useLoad<Row[]>(can("docs.read") && f.bids && !o.international ? `/organisations/${org}/compliance` : null), support = useLoad<Row[]>(`/organisations/${org}/support-access`);
  const [limit] = useState(() => Date.now() + 45 * 864e5);
  const open = bids.data?.filter((b) => ["deciding", "preparing", "ready"].includes(b.stage)) ?? [], soon = papers.data?.filter((p) => p.valid_until && new Date(p.valid_until).getTime() < limit) ?? [];
  return <><Head title="Overview" />{support.data?.filter((s) => s.status === "requested" || s.status === "pending").map((s) => <div key={s.id} className="mb-6"><Note tone="warn" title="Afrivexis support asks to see your records"><p>{s.reason}</p><p>They can look for a limited time. Everything they open is recorded in your activity list.</p>{can("support.approve") ? <div className="mt-3 flex gap-2">{[true, false].map((approve) => <Act key={String(approve)} className="btn btn-line btn-small" run={async () => { await api(`/organisations/${org}/support-access/${s.id}`, { method: "POST", body: { approve } }); support.reload(); }}>{approve ? "Allow" : "Refuse"}</Act>)}</div> : <p>An Owner decides.</p>}</Note></div>)}
    <div className="grid gap-10 xl:grid-cols-2">
      {company.data && <section><h2>Company page</h2><p className="mt-2"><strong>{company.data.completeness.percent}% complete.</strong> {company.data.published ? "It is public." : "Only your team can see it."}</p><progress className="mt-2 h-2.5 w-full accent-tick" max={100} value={company.data.completeness.percent} aria-label="Company page complete" />{!!company.data.completeness.next.length && <><p className="mt-3 font-medium">Next, add:</p><ul className="list-disc pl-5">{company.data.completeness.next.slice(0, 3).map((x: string) => <li key={x}>{x}</li>)}</ul></>}<Link className="btn btn-line btn-small mt-4" href={`/orgs/${org}/company`}>Edit the page</Link></section>}
      {ready.data && <section><h2>Tender readiness</h2><p className="mt-2"><strong>{ready.data.ready} of {ready.data.of}</strong> usual papers are ready.</p><progress className="mt-2 h-2.5 w-full accent-tick" max={ready.data.of || 1} value={ready.data.ready} aria-label="Papers ready" /><Link className="btn btn-line btn-small mt-4" href={`/orgs/${org}/readiness`}>See what is missing</Link></section>}
      {bids.data && <section><h2>Bids in progress</h2>{open.length ? <ul className="rows mt-2">{open.map((b) => <li key={b.id} className="py-3"><Link className="font-semibold hover:underline" href={`/orgs/${org}/bids/${b.id}`}>{b.title}</Link><p className="flex flex-wrap items-center gap-2 text-soft"><Closing at={b.closes_at} />{b.done} of {plural(b.tasks, "task")} done</p></li>)}</ul> : <p className="mt-2 text-soft">None yet. Open a tender and press “Start a bid”.</p>}</section>}
      {!!soon.length && <section><h2>Papers that expire soon</h2><ul className="rows mt-2">{soon.map((p) => <li key={p.id} className="flex justify-between gap-3 py-3"><Link className="hover:underline" href={`/orgs/${org}/compliance`}>{p.name}</Link><Badge tone={new Date(p.valid_until) < new Date() ? "bad" : "warn"}>{day(p.valid_until)}</Badge></li>)}</ul></section>}
      <section><h2>Details</h2><div className="mt-3"><Facts items={[["Kind", words(o.kind)], ["Plan", o.plan?.name], ["Verification", o.verification_level ? `Level ${o.verification_level}` : "Not verified"], ["Your permissions", plural(o.permissions.length, "permission")], ["Website", o.official_url && <Out key="w" href={o.official_url}>{o.official_url}</Out>]]} /></div></section>
    </div></>;
}

export function OrgList() {
  return <Gate>{(me) => <div className="wrap max-w-4xl py-8"><PageHead title="Your merchant accounts" intro="One for each business or body you work for, or for yourself. You can belong to several."><Link className="btn btn-main" href="/orgs/new">Open a merchant account</Link></PageHead>{me.organisations.length ? <ul className="rows">{me.organisations.map((o: Row) => <li key={o.id} className="flex flex-wrap items-center justify-between gap-3 py-4"><div><Link className="font-head font-semibold hover:underline" href={`/orgs/${o.id}`}>{o.name}</Link><p className="text-soft">{o.roles.map(words).join(", ")}</p></div>{o.institution_status === "pending" && <Badge tone="warn">Not confirmed</Badge>}</li>)}</ul> : <Empty title="You do not have a merchant account yet"><p>Open one to post, publish a page, ask for quotations and work on bids.</p></Empty>}</div>}</Gate>;
}
export function NewOrg() {
  const { api, me, meta, reloadMe } = useApp(), router = useRouter(), params = useSearchParams(), asked = params.get("as"), far = params.get("from") === "abroad", [similar, setSimilar] = useState<{ list: Row[]; body: Row } | null>(null);
  const as = CATEGORIES.find((c) => c.key === asked), start = { country_code: far ? meta.seller_countries?.find((c: Row) => c.code === me?.profile?.country_code)?.code : "ZA", supplies: as?.key !== "investor", buys: ["maker", "trader", "builder"].includes(as?.key ?? ""), company_types: as?.types.length === 1 ? as.types : [] };
  const create = async (x: Row) => { const v = abroad(x.country_code) ? { ...x, kind: "registered", supplies: true } : x, r = await api("/organisations", { method: "POST", body: v }); await reloadMe(); router.push(r.international ? `/orgs/${r.id}/selling` : `/portal?org=${r.id}`); };
  return <Gate>{() => <div className="wrap max-w-3xl py-8"><PageHead title="Open a merchant account" intro={far ? "For a registered company outside Africa that sells to African buyers. We check the company before anything is public." : "Free, and it takes about two minutes. You need one to post. To search, save or learn, you do not."} back={{ href: "/portal", label: "Merchant portal" }} />
    {similar && <div className="mb-6"><Note tone="warn" title="Is it one of these?"><ul className="rows mt-2">{similar.list.map((s) => <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5"><span className="font-semibold">{s.name}</span><FormButton label="Ask to join" fields={[{ name: "message", label: "Say who you are", kind: "long" }]} submit="Ask to join" done="We told the owners. They will answer you." send={(v) => api(`/organisations/${s.id}/join-requests`, { method: "POST", body: v })} /></li>)}</ul><Act className="btn btn-main btn-small mt-3" run={() => create(similar.body)}>None of these. Create mine</Act></Note></div>}
    <Form fields={organisationForm} start={start} submit="Open the account" send={async (v) => { const list = v.kind === "individual" ? [] : await api<Row[]>(`/organisations/similar?name=${encodeURIComponent(v.name)}${v.registration_number ? `&registration_number=${encodeURIComponent(v.registration_number)}` : ""}`); if (list.length && !similar) { setSimilar({ list, body: v }); scrollTo(0, 0); } else await create(v); }} /></div>}</Gate>;
}
