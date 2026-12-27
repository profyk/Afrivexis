"use client";
import dynamic from "next/dynamic";
import Link from "@afrivexis/ui/link";
import { useRouter, useSearchParams } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ComponentType, type ReactNode } from "react";
import { AFRICA, countryName, abroad, CATEGORIES, clean, COMPANY_TYPE, count, day, INSTITUTION, JOB_WORDS, money, ORG_KIND, organisationForm, plural, words, type Field, type Row } from "@afrivexis/shared";
import { Area, FormButton, Gate, Hero, type NavItem } from "@afrivexis/ui/area";
import { Lines, Panel, Stat } from "@afrivexis/ui/charts";
import { Act, Loading, useApp, useLoad, View } from "@afrivexis/ui/client";
import { Nation } from "@afrivexis/ui/flag";
import { Form } from "@afrivexis/ui/form";
import { MERCHANT_STEPS, Steps } from "@afrivexis/ui/steps";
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
  ["farming", "Harvests and animals", "Be found", "org.read", "farming", load(() => import("./org-farming").then((m) => m.Farming)), african],
  ["transport", "Transport services", "Be found", "org.read", "transport", load(() => import("./org-transport").then((m) => m.Transport)), african],
  ["extractives", "Mining, oil and gas", "Be found", "org.read", "extractives", load(() => import("./org-extractives").then((m) => m.Extractives)), african],
  ["connections", "Connections", "Be found", "network.request", "messaging", load(() => import("./org-company").then((m) => m.Connections))],
  ["supply", "Plan a project", "Buy and sell", "org.read", "business_matching", load(() => import("./org-supply").then((m) => m.Supply)), african],
  ["needs", "What we need", "Buy and sell", "org.read", "business_matching", load(() => import("./org-matches").then((m) => m.Needs))],
  ["partners", "Businesses that fit", "Buy and sell", "network.request", "business_matching", load(() => import("./org-matches").then((m) => m.Partners))],
  ["rfqs", "Ask for quotations", "Buy and sell", "rfq.manage", "rfqs", load(() => import("./org-trade").then((m) => m.Rfqs)), (o) => o.buys],
  ["quotations", "Quotations we send", "Buy and sell", "quote.read", "rfqs", load(() => import("./org-trade").then((m) => m.Quotations)), (o) => o.supplies],
  ["projects", "Jobs won and given", "Buy and sell", "projects.read", "projects", load(() => import("./org-projects").then((m) => m.Projects))],
  ["sales", "Invoices to clients", "Buy and sell", "sales.read", "client_invoices", load(() => import("./org-sales").then((m) => m.Sales))],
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
  ["invoices", "Invoices from Afrivexis", "Settings", "billing.read", null, load(() => import("./org-settings").then((m) => m.Invoices))],
  ["integrations", "Connect systems", "Settings", "api.manage", "partner_api", load(() => import("./org-settings").then((m) => m.Integrations))],
  ["activity", "Activity", "Settings", "activity.read", null, load(() => import("./org-settings").then((m) => m.Activity))],
  ["settings", "Organisation settings", "Settings", "org.read", null, load(() => import("./org-settings").then((m) => m.Settings))],
];

const ICONS: Record<string, string> = { "Find work": "briefcase-outline", "Be found": "storefront-outline", "Buy and sell": "basket-outline", Share: "newspaper-outline", Settings: "settings-outline" };
const Org = createContext<(Omit<OrgProps, "path"> & { mine: Page[] }) | null>(null);
/** The menu around every page of one merchant account. It stays in place while the pages inside it change. */
export function OrgFrame({ org, children }: { org: string; children: ReactNode }) { return <Gate>{() => <Inside key={org} org={org}>{children}</Inside>}</Gate>; }
/** One page of a merchant account, if the person's role opens it. */
export function OrgPage({ path }: { path: string[] }) {
  const x = useContext(Org);
  if (!x) return null;
  const { mine, ...rest } = x, props = { ...rest, path: path.slice(1) };
  if (!path.length) return <Overview {...props} />;
  const Body = mine.find(([s]) => s === path[0])?.[5];
  return Body ? <Body {...props} /> : <Empty title="You cannot open this page"><p>Your role does not include it, or it is not switched on.</p></Empty>;
}
function Inside({ org, children }: { org: string; children: ReactNode }) {
  const { meta, me } = useApp(), l = useLoad(`/organisations/${org}`);
  if (!l.data) return <div className="wrap py-10"><View from={l}>{() => null}</View></div>;
  const o = l.data, can = (p: string) => o.permissions.includes(p);
  const mine = PAGES.filter(([, , , need, feature, , show]) => (!need || can(need)) && (!feature || meta.features[feature]) && (!show || show(o)));
  const nav: NavItem[] = [{ href: "/portal", label: "Portal home", icon: "storefront-outline" }, { href: `/orgs/${org}`, label: "Overview", icon: "home-outline" }, ...mine.map(([s, label, group]) => ({ href: `/orgs/${org}/${s}`, label, group }))];
  return <Area title={o.name} nav={nav} icons={ICONS} top={me!.organisations.length > 1 && <Switch id={org} />}>
    {o.institution_status === "pending" && <div className="mb-6"><Note tone="warn" title="Institution not confirmed">You can use everything here. Your pages carry this label until our team confirms who you are.</Note></div>}
    {o.caution_note && <div className="mb-6"><Note tone="bad" title="A caution shows on your page">{o.caution_note} <Link className="link" href="/contact?topic=support">Ask for a review</Link></Note></div>}
    {o.status !== "active" && <div className="mb-6"><Note tone="bad" title={`This organisation is ${o.status}`} /></div>}
    <Org.Provider value={{ org, o, can, reload: l.reload, mine }}>{children}</Org.Provider></Area>;
}
function Switch({ id }: { id: string }) { const { me } = useApp(), router = useRouter(); return <select aria-label="Switch organisation" className="field mb-3" value={id} onChange={(e) => router.push(`/orgs/${e.target.value}`)}>{me!.organisations.map((x: Row) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>; }

function Overview({ org, o, can }: OrgProps) {
  const { api, meta } = useApp(), f = meta.features;
  const company = useLoad(can("company.edit") && f.companies ? `/organisations/${org}/company` : null), bids = useLoad<Row[]>(can("opps.team") && f.bids ? `/organisations/${org}/bids` : null), ready = useLoad(can("docs.read") && f.readiness && !o.international ? `/organisations/${org}/readiness` : null), papers = useLoad<Row[]>(can("docs.read") && f.bids && !o.international ? `/organisations/${org}/compliance` : null), support = useLoad<Row[]>(`/organisations/${org}/support-access`);
  const [limit] = useState(() => Date.now() + 45 * 864e5);
  const open = bids.data?.filter((b) => ["deciding", "preparing", "ready"].includes(b.stage)) ?? [], soon = papers.data?.filter((p) => p.valid_until && new Date(p.valid_until).getTime() < limit) ?? [];
  const pulse = useLoad(`/organisations/${org}/pulse`), p = pulse.data, month = (d: string) => new Date(`${d}T12:00:00Z`).toLocaleDateString("en-ZA", { month: "short", year: "numeric" }), short = (n: number) => new Intl.NumberFormat("en-ZA", { notation: "compact", maximumFractionDigits: 1 }).format(n), sale = p?.sales?.[0];
  const quick = ([["rfqs/new", "Ask for quotations", "basket-outline", can("rfq.manage") && f.rfqs && o.buys], ["sales/new", "Make an invoice", "reader-outline", can("sales.manage") && f.client_invoices && !o.international], ["matches", "Find work", "search-outline", can("opps.team") && !o.international], ["company", "Edit our page", "storefront-outline", can("company.edit") && f.companies]] as [string, string, string, boolean][]).filter((x) => x[3]);
  return <><Hero over={o.name} title="Overview" quick={quick.map(([slug, label, icon]) => [`/orgs/${org}/${slug}`, label, icon])} />
    {p && <><dl className="mb-5 grid gap-4 sm:grid-cols-2 2xl:grid-cols-4 empty:hidden">{sale && <Stat label="Clients still owe you" value={money(sale.open / 100, sale.currency)} note={sale.late ? `${money(sale.late / 100, sale.currency)} is late` : "Nothing is late"} tone={sale.late ? "bad" : "plain"} href={`/orgs/${org}/sales`} />}{p.quotes && <Stat label="Quotations waiting for an answer" value={count(p.quotes.waiting)} note={`${count(p.quotes.won)} won, ${count(p.quotes.lost)} not won`} rows={p.quotes.points} of="sent" href={`/orgs/${org}/quotations`} />}{p.requests && o.buys && <Stat label="Your open requests" value={count(p.requests.open)} note={`${plural(p.requests.answers, "quotation")} to compare`} href={`/orgs/${org}/rfqs`} />}{p.contacts && <Stat label="Businesses that want to connect" value={count(p.contacts.waiting)} note={`${plural(p.contacts.made, "connection")} made`} href={`/orgs/${org}/connections`} />}</dl>
      <div className="mb-5 grid gap-5 xl:grid-cols-2 empty:hidden">{p.sales?.map((x: Row) => <Panel key={x.currency} title={`Invoices and payments in ${x.currency}`} intro="Each month, for the last 12 months"><Lines label={`Invoiced and paid in ${x.currency} each month`} when={month} show={short} rows={x.points.map((y: Row) => ({ day: y.day, sent: y.sent / 100, paid: y.paid / 100 }))} series={[{ key: "sent", label: "Invoiced" }, { key: "paid", label: "Paid" }]} /></Panel>)}{p.quotes?.points.some((x: Row) => x.sent) && <Panel title="Quotations" intro="Sent each month, and how many of those you won"><Lines label="Quotations sent and won each month" when={month} rows={p.quotes.points} series={[{ key: "sent", label: "Sent" }, { key: "won", label: "Won" }]} /></Panel>}</div></>}
    {support.data?.filter((s) => s.status === "requested" || s.status === "pending").map((s) => <div key={s.id} className="mb-6"><Note tone="warn" title="Afrivexis support asks to see your records"><p>{s.reason}</p><p>They can look for a limited time. Everything they open is recorded in your activity list.</p>{can("support.approve") ? <div className="mt-3 flex gap-2">{[true, false].map((approve) => <Act key={String(approve)} className="btn btn-line btn-small" run={async () => { await api(`/organisations/${org}/support-access/${s.id}`, { method: "POST", body: { approve } }); support.reload(); }}>{approve ? "Allow" : "Refuse"}</Act>)}</div> : <p>An Owner decides.</p>}</Note></div>)}
    <div className="grid gap-5 xl:grid-cols-2">
      {company.data && <section className="card !p-5"><h2>Company page</h2><p className="mt-2"><strong>{company.data.completeness.percent}% complete.</strong> {company.data.published ? "It is public." : "Only your team can see it."}</p><progress className="mt-2 h-2.5 w-full accent-tick" max={100} value={company.data.completeness.percent} aria-label="Company page complete" />{!!company.data.completeness.next.length && <><p className="mt-3 font-medium">Next, add:</p><ul className="list-disc pl-5">{company.data.completeness.next.slice(0, 3).map((x: string) => <li key={x}>{x}</li>)}</ul></>}<Link className="btn btn-line btn-small mt-4" href={`/orgs/${org}/company`}>Edit the page</Link></section>}
      {ready.data && <section className="card !p-5"><h2>Tender readiness</h2><p className="mt-2"><strong>{ready.data.ready} of {ready.data.of}</strong> usual papers are ready.</p><progress className="mt-2 h-2.5 w-full accent-tick" max={ready.data.of || 1} value={ready.data.ready} aria-label="Papers ready" /><Link className="btn btn-line btn-small mt-4" href={`/orgs/${org}/readiness`}>See what is missing</Link></section>}
      {bids.data && <section className="card !p-5"><h2>Bids in progress</h2>{open.length ? <ul className="rows mt-2">{open.map((b) => <li key={b.id} className="py-3"><Link className="font-semibold hover:underline" href={`/orgs/${org}/bids/${b.id}`}>{b.title}</Link><p className="flex flex-wrap items-center gap-2 text-soft"><Closing at={b.closes_at} />{b.done} of {plural(b.tasks, "task")} done</p></li>)}</ul> : <p className="mt-2 text-soft">None yet. Open a tender and press “Start a bid”.</p>}</section>}
      {!!soon.length && <section className="card !p-5"><h2>Papers that expire soon</h2><ul className="rows mt-2">{soon.map((p) => <li key={p.id} className="flex justify-between gap-3 py-3"><Link className="hover:underline" href={`/orgs/${org}/compliance`}>{p.name}</Link><Badge tone={new Date(p.valid_until) < new Date() ? "bad" : "warn"}>{day(p.valid_until)}</Badge></li>)}</ul></section>}
      <section className="card !p-5"><h2>Details</h2><div className="mt-3"><Facts items={[["Kind", words(o.kind)], ["Plan", o.plan?.name], ["Verification", o.verification_level ? `Level ${o.verification_level}` : "Not verified"], ["Your permissions", plural(o.permissions.length, "permission")], ["Website", o.official_url && <Out key="w" href={o.official_url}>{o.official_url}</Out>]]} /></div></section>
    </div></>;
}

export function OrgList() {
  return <Gate>{(me) => <div className="wrap max-w-4xl py-8"><PageHead title="Your merchant accounts" intro="One for each business or body you work for, or for yourself. You can belong to several."><Link className="btn btn-main" href="/orgs/new">Open a merchant account</Link></PageHead>{me.organisations.length ? <ul className="rows">{me.organisations.map((o: Row) => <li key={o.id} className="flex flex-wrap items-center justify-between gap-3 py-4"><div><Link className="font-head font-semibold hover:underline" href={`/orgs/${o.id}`}>{o.name}</Link><p className="text-soft">{o.roles.map(words).join(", ")}</p></div>{o.institution_status === "pending" && <Badge tone="warn">Not confirmed</Badge>}</li>)}</ul> : <Empty title="You do not have a merchant account yet"><p>Open one to post, publish a page, ask for quotations and work on bids.</p></Empty>}</div>}</Gate>;
}
const KIND_TEXT: Record<string, string> = { individual: "Just you, in your own name", informal: "You trade, but you are not registered", registered: "A company with a registration number", institution: "Government, bank, NGO, chamber, university" };
/** The questions of `organisationForm`, over three pages. */
const PARTS = [["kind", "name", "country_code", "region_id", "city"], ["company_types", "institution_type", "supplies", "buys"], ["official_url", "registration_number"]];
const part = (i: number) => PARTS[i].flatMap((n) => organisationForm.filter((f) => f.name === n)).map((f): Field => f.name === "kind" ? { ...f, kind: "choice", options: f.options!.map((o) => ({ ...o, text: KIND_TEXT[o.value] })) } : f);
/** Keeps unfinished answers on this device only, so someone can close the page and go on later. */
function Kept({ at, step, v }: { at: string; step: number; v: Row }) { useEffect(() => { try { localStorage.setItem(at, JSON.stringify({ step, v })); } catch { /* storage can be switched off */ } }, [at, step, v]); return null; }

export function NewOrg() { return <Gate>{(me) => <Opening key={me.id} me={me} />}</Gate>; }
function Opening({ me }: { me: Row }) {
  const { api, meta, reloadMe } = useApp(), router = useRouter(), params = useSearchParams(), asked = params.get("as"), far = params.get("from") === "abroad", at = `opening-${me.id}`, [similar, setSimilar] = useState<{ list: Row[]; body: Row } | null>(null);
  const [{ step, v, back }, set] = useState<{ step: number; v: Row; back?: boolean }>(() => {
    try { const kept = JSON.parse(localStorage.getItem(at) ?? "null"); if (kept?.v?.name && PARTS[kept.step]) return { ...kept, back: true }; } catch { /* start afresh */ }
    const as = CATEGORIES.find((c) => c.key === asked); return { step: 0, v: { country_code: far ? meta.seller_countries?.find((c: Row) => c.code === me.profile?.country_code)?.code : AFRICA.includes(me.profile?.country_code) ? me.profile.country_code : null, supplies: as?.key !== "investor", buys: ["maker", "trader", "builder"].includes(as?.key ?? ""), company_types: as?.types.length === 1 ? as.types : [] } };
  });
  const turn = (to: number, x: Row) => { set({ step: to, v: x }); setSimilar(null); scrollTo(0, 0); }, fields = part(step), last = step === PARTS.length - 1;
  const create = async (x: Row) => { const body = abroad(x.country_code) ? { ...x, kind: "registered", supplies: true } : x, r = await api("/organisations", { method: "POST", body }); try { localStorage.removeItem(at); } catch { /* nothing was kept */ } let job = null; try { job = localStorage.getItem(JOB_WORDS); } catch { /* nothing was kept */ } await reloadMe(); router.push(r.international ? `/orgs/${r.id}/selling` : job ? `/orgs/${r.id}/supply` : `/portal?org=${r.id}`); };
  const open = async (x: Row) => { const list = x.kind === "individual" ? [] : await api<Row[]>(`/organisations/similar?name=${encodeURIComponent(x.name)}${x.registration_number ? `&registration_number=${encodeURIComponent(x.registration_number)}` : ""}`); if (list.length && !similar) { setSimilar({ list, body: x }); scrollTo(0, 0); } else await create(x); };
  const kinds = [...(v.company_types ?? []).map((t: string) => COMPANY_TYPE[t as keyof typeof COMPANY_TYPE] ?? t), ...(v.kind === "institution" && v.institution_type ? [INSTITUTION[v.institution_type as keyof typeof INSTITUTION]] : [])];
  return <div className="wrap max-w-3xl py-8"><PageHead title={["Tell us about your business", "What do you do?", "Check and open"][step]} intro={step ? undefined : far ? "For a registered company outside Africa that sells to African buyers. We check the company before anything is public." : "Free, and it takes about two minutes. You need this to post. To search, save or learn, you do not."} back={{ href: "/portal", label: "Merchant portal" }} />
    <Steps names={MERCHANT_STEPS} at={step + 2} />
    {back && <div className="mb-6"><Note title="Welcome back">Your answers are still here, so you can go on where you stopped. <button type="button" className="link" onClick={() => { try { localStorage.removeItem(at); } catch { /* nothing was kept */ } turn(0, { country_code: me.profile?.country_code, supplies: true, company_types: [] }); }}>Start again</button></Note></div>}
    {step === 1 && !abroad(v.country_code) && meta.countries.find((c: Row) => c.code === v.country_code)?.status !== "active" && <div className="mb-6"><Note title={`What is open in ${countryName(v.country_code)}`}>You can open your page, show products and services, and answer opportunities. Some adverts, such as transport, need legal papers. We open those one country at a time, after we have read its rules.</Note></div>}
    {similar && <div className="mb-6"><Note tone="warn" title="Is it one of these?"><ul className="rows mt-2">{similar.list.map((s) => <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5"><span className="font-semibold">{s.name}</span><FormButton label="Ask to join" fields={[{ name: "message", label: "Say who you are", kind: "long" }]} submit="Ask to join" done="We told the owners. They will answer you." send={(x) => api(`/organisations/${s.id}/join-requests`, { method: "POST", body: x })} /></li>)}</ul><Act className="btn btn-main btn-small mt-3" run={() => create(similar.body)}>None of these. Create mine</Act></Note></div>}
    {last && <dl className="mb-6 grid gap-x-8 gap-y-4 rounded-[12px] bg-mist p-5 sm:grid-cols-2">{([["Name", v.name, 0], ["Kind", abroad(v.country_code) ? "Company outside Africa" : ORG_KIND[v.kind as keyof typeof ORG_KIND], 0], ["Where", <Nation key="w" code={v.country_code}>{[v.city, meta.regions.find((r: Row) => r.id === v.region_id)?.name, countryName(v.country_code)].filter(Boolean).join(", ")}</Nation>, 0], ["What you do", kinds.join(", "), 1]] as [string, ReactNode, number][]).filter(([, x]) => x).map(([k, x, to]) => <div key={k}><dt className="text-[.95rem] text-soft">{k}</dt><dd className="font-semibold">{x} <button type="button" className="link ml-1 font-normal" onClick={() => turn(to, v)}>Change<span className="sr-only"> {k.toLowerCase()}</span></button></dd></div>)}</dl>}
    <Form key={step} fields={fields} start={v} submit={last ? "Open the account" : "Next"} extra={step > 0 && <button type="button" className="btn btn-line" onClick={() => turn(step - 1, v)}>Back</button>} send={async (x, all) => last ? open({ ...answers(v), ...x }) : turn(step + 1, { ...v, ...all })}>{(now) => <Kept at={at} step={step} v={now} />}</Form>
    <p className="mt-6 text-[.95rem] text-soft">{last ? "After this you can ask our team to check who you are, for free. A checked account shows a badge." : "Your answers are kept on this device, so you can close the page and finish later."}</p></div>;
}
/** Only what the first two pages asked and still applies, for example no categories for an institution. */
const answers = (v: Row) => clean(PARTS.slice(0, 2).flat().flatMap((n) => organisationForm.filter((f) => f.name === n)), v);
