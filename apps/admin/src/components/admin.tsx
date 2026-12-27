"use client";
import dynamic from "next/dynamic";
import Link from "@afrivexis/ui/link";
import { createContext, useContext, useEffect, useState, type ComponentType, type ReactNode } from "react";
import { CATEGORY, count, countryName, type Field, money, opts, plural, words, type PageOf, type Row } from "@afrivexis/shared";
import { Area, FormButton, Gate, Hero, type NavItem } from "@afrivexis/ui/area";
import { usePathname } from "next/navigation";
import { Act, Loading, Modal, useApp, useLoad, View } from "@afrivexis/ui/client";
import { supabase } from "@afrivexis/ui/lib/supabase";
import { Bars, Lines, Panel, Stat } from "@afrivexis/ui/charts";
import { Icon } from "@afrivexis/ui/icon";
import { Badge, Empty, Note } from "@afrivexis/ui/ui";

export type AdminProps = { can: (p: string) => boolean; path: string[]; me: Row };
export const reason: Field = { name: "note", label: "Reason", kind: "long", required: true, help: "Kept in the audit record." };
export const pick = (name: string, label: string, o: Record<string, string>, extra: Partial<Field> = {}): Field => ({ name, label, kind: "select", options: opts(o), required: true, ...extra });
/** Choices written as plain words: ["to_review", …] becomes labelled options. */
export const say = (...x: string[]) => Object.fromEntries(x.map((k) => [k, words(k)]));
export const country = countryName;
export const Pages = ({ d, go }: { d: PageOf; go: (p: number) => void }) => <div className="mt-5 flex items-center gap-3">{d.page > 1 && <button type="button" className="btn btn-line btn-small" onClick={() => go(d.page - 1)}>Back</button>}<span className="text-soft">{count(d.total)} in total</span>{d.page * d.size < d.total && <button type="button" className="btn btn-line btn-small" onClick={() => go(d.page + 1)}>More</button>}</div>;
/** A row of choices above a list. */
export const Tabs = ({ value, set, items, label }: { value: string; set: (v: string) => void; items: Record<string, string>; label: string }) => <div role="group" aria-label={label} className="mb-5 flex flex-wrap gap-2">{Object.entries(items).map(([k, l]) => <button key={k} type="button" aria-pressed={value === k} className="btn btn-line btn-small aria-pressed:bg-navy aria-pressed:text-white" onClick={() => set(k)}>{l}</button>)}</div>;
export function Search({ onFind, label }: { onFind: (q: string) => void; label: string }) { const [q, set] = useState(""); return <form role="search" className="mb-5 flex max-w-xl gap-2" onSubmit={(e) => { e.preventDefault(); onFind(q); }}><input aria-label={label} placeholder={label} className="field" value={q} onChange={(e) => set(e.target.value)} /><button className="btn btn-main">Search</button></form>; }
export const Table = ({ head, children }: { head: string[]; children: ReactNode }) => <div className="relative overflow-x-auto" tabIndex={0}><table className="table"><thead><tr>{head.map((h) => <th key={h} scope="col">{h || <span className="sr-only">Actions</span>}</th>)}</tr></thead><tbody>{children}</tbody></table></div>;
/** Yes or no with a recorded reason. */
export const Decide = ({ yes = "Approve", no = "Send back", send, extra = [] }: { yes?: string; no?: string; send: (approve: boolean, v: Row) => Promise<unknown>; extra?: Field[] }) => <><FormButton className="btn btn-main btn-small" label={yes} fields={[...extra, reason]} send={(v) => send(true, v)} /><FormButton className="btn btn-bad btn-small" label={no} fields={[reason]} send={(v) => send(false, v)} /></>;

const from = (file: () => Promise<Record<string, unknown>>, name: string) => dynamic(() => file().then((m) => m[name] as ComponentType<AdminProps>), { loading: () => <Loading /> });
const research = () => import("./admin-research"), content = () => import("./admin-content"), people = () => import("./admin-people"), checks = () => import("./admin-checks"), team = () => import("./admin-team"), setup = () => import("./admin-setup"), access = () => import("./admin-access"), help = () => import("./admin-support");
type Desk = [slug: string, label: string, group: string, needs: string[], view: ComponentType<AdminProps>, queue?: string];
const ICONS: Record<string, string> = { "Help desk": "help-buoy-outline", Research: "search-outline", Checks: "shield-checkmark-outline", Members: "people-outline", Money: "wallet-outline", "Offices and team": "business-outline", "Admin access": "key-outline", "Website and email": "newspaper-outline", "Law and control": "reader-outline", "Set-up": "settings-outline" };
const DESKS: Desk[] = [
  ["insights", "Insights", "", ["dashboard.read"], from(() => import("./admin-insights"), "Insights")],
  ["support", "Help desk", "Help desk", ["tickets.handle", "tickets.billing", "compliance.manage"], from(help, "HelpDesk"), "tickets"], ["inbox", "Contact messages", "Help desk", ["inbox.handle"], from(content, "Inbox"), "inbox"],
  ["opportunities", "Opportunities", "Research", ["opps.edit"], from(research, "Opportunities"), "opportunities"], ["sources", "Sources", "Research", ["sources.edit", "sources.confirm"], from(() => import("./admin-sources"), "Sources"), "sources"], ["reports", "Reported problems", "Research", ["corrections.handle", "reports.handle"], from(research, "Reports"), "reports"], ["verification", "Company checks", "Research", ["verify.decide"], from(research, "Verification"), "verification"],
  ["diligence", "Due diligence", "Checks", ["diligence.do"], from(checks, "Diligence"), "diligence"], ["credit", "Finds and inventions", "Checks", ["credit.handle"], from(() => import("./admin-minerals"), "Credit"), "credit"], ["safety", "Safety", "Checks", ["reports.handle"], from(checks, "Safety")], ["campaigns", "Campaigns", "Checks", ["content.publish"], from(checks, "Campaigns")], ["stories", "Tutorials, news and pictures", "Checks", ["content.publish"], from(() => import("./admin-stories"), "Stories"), "stories"], ["products", "Offers to check", "Checks", ["content.publish"], from(() => import("./admin-products"), "Products"), "products"], ["transport", "Transport papers", "Checks", ["verify.decide"], from(() => import("./admin-transport"), "Transport"), "transport"], ["extractives", "Mining, oil and gas", "Checks", ["verify.decide"], from(() => import("./admin-extractives"), "Extractives"), "extractives"], ["farming", "Farm papers", "Checks", ["verify.decide"], from(() => import("./admin-farming"), "Farming"), "farming"], ["projects", "Jobs and cases", "Checks", ["projects.check"], from(() => import("./admin-projects"), "Projects"), "projects"], ["showcases", "Sites and finished work", "Checks", ["content.publish"], from(() => import("./admin-projects"), "Showcases"), "showcases"], ["reviews", "Mentors and events", "Checks", ["content.publish"], from(checks, "Reviews"), "mentors"], ["results", "Results and impact", "Checks", ["impact.record"], from(checks, "Results")],
  ["users", "People", "Members", ["users.find"], from(people, "Users")], ["organisations", "Organisations", "Members", ["orgs.find"], from(people, "Organisations")], ["cases", "Cases and appeals", "Members", ["cases.read", "institutions.approve"], from(people, "Cases"), "cases"],
  ["finance", "Money overview", "Money", ["finance.read"], from(() => import("./admin-finance"), "Finance")], ["payments", "Payments", "Money", ["finance.read"], from(() => import("./admin-payments"), "Payments"), "payments"], ["invoices", "Invoices", "Money", ["finance.read", "billing.details"], from(() => import("./admin-invoices"), "Invoices"), "invoices"], ["plans", "Plans and prices", "Money", ["plans.manage"], from(setup, "Plans")], ["sponsored", "Sponsored places", "Money", ["sponsor.manage"], from(setup, "Sponsored")],
  ["regions", "Africa by region", "Offices and team", ["office.dashboard"], from(team, "Regions")], ["offices", "Offices", "Offices and team", ["workforce.read"], from(team, "Offices")], ["workforce", "Workforce", "Offices and team", ["workforce.read"], from(team, "Staff")], ["tasks", "Tasks", "Offices and team", ["workforce.read"], from(team, "Tasks")], ["announcements", "Announcements", "Offices and team", ["workforce.read"], from(team, "Announcements")], ["partners", "Partners", "Offices and team", ["partners.manage"], from(team, "Partners")],
  ["access", "Invitations and access", "Admin access", ["staff.manage", "staff.invite", "audit.read"], from(access, "Access")], ["roles", "Roles", "Admin access", ["workforce.read"], from(access, "Roles")], ["security", "Sign-in security", "Admin access", ["security.read"], from(access, "Security")],
  ["content", "Pages, lessons and legal", "Website and email", ["content.edit"], from(content, "Content"), "pages"], ["feed", "News feed", "Website and email", ["content.edit", "content.publish"], from(() => import("./admin-feed"), "NewsFeed")], ["minerals", "Minerals guide", "Website and email", ["content.publish"], from(() => import("./admin-minerals"), "Minerals")], ["gaps", "Gaps to fill", "Website and email", ["gaps.edit"], from(() => import("./admin-gaps"), "Gaps")], ["site", "Website wording", "Website and email", ["site.edit"], from(content, "Wording"), "wording"], ["notices", "Notices and redirects", "Website and email", ["site.edit"], from(content, "Notices")], ["languages", "Languages", "Website and email", ["site.edit"], from(content, "Languages")], ["email", "Email design", "Website and email", ["email.manage"], from(() => import("./admin-email"), "Email")],
  ["trade", "Trade rules", "Law and control", ["rules.manage"], from(() => import("./admin-trade"), "Trade")], ["compliance", "Legal and compliance", "Law and control", ["compliance.manage", "legal.publish"], from(checks, "Compliance")], ["audit", "Audit record", "Law and control", ["audit.read"], from(checks, "Audit")],
  ["features", "Features", "Set-up", ["flags.manage"], from(setup, "Features")], ["sectors", "Industries", "Set-up", ["taxonomy.edit"], from(() => import("./admin-industries"), "Industries")], ["industry-facts", "Industry facts", "Law and control", ["rules.manage"], from(() => import("./admin-industries"), "IndustryFacts")], ["readiness", "Tender papers list", "Set-up", ["content.edit"], from(setup, "ReadinessItems")], ["matching", "Matching", "Set-up", ["taxonomy.edit"], from(() => import("./admin-matching"), "Matching")], ["countries", "Countries", "Set-up", ["country.manage"], from(setup, "Countries")], ["health", "System health", "Set-up", ["integrations.read"], from(checks, "Health")],
];

type Inner = { me: Row; can: AdminProps["can"]; dash: ReturnType<typeof useLoad<Row>>; nav: NavItem[]; mine: Desk[] };
const Desks = createContext<Inner | null>(null);
/** The menu around every page of the panel. It stays in place while the pages inside it change. */
export function AdminFrame({ children }: { children: ReactNode }) { return <Gate>{(me) => <Inside me={me}>{children}</Inside>}</Gate>; }
/** One page of the panel, if the person's role opens it. */
export function AdminPage({ path }: { path: string[] }) {
  const x = useContext(Desks);
  if (!x) return null;
  if (!path.length) return <Dashboard from={x.dash} nav={x.nav} me={x.me} can={x.can} />;
  const Body = x.mine.find(([slug]) => slug === path[0])?.[4];
  return Body ? <Body can={x.can} path={path.slice(1)} me={x.me} /> : <Empty title="Your role does not include this page"><Link className="link" href="/admin">Back to the dashboard</Link></Empty>;
}
/** Signs out on this device and comes back to the same page after signing in. */
const signInAgain = async (why = "") => { await supabase().auth.signOut({ scope: "local" }); location.assign(`/sign-in?next=${encodeURIComponent(location.pathname)}${why}`); };
const Closed = ({ title, children, act }: { title: string; children: ReactNode; act?: ReactNode }) => <div className="wrap max-w-2xl py-16"><h1 className="!text-[1.6rem]">{title}</h1><p className="mt-2 text-soft">{children}</p>{act && <div className="mt-5 flex flex-wrap gap-2">{act}</div>}</div>;
function Inside({ me, children }: { me: Row; children: ReactNode }) {
  const at = usePathname();
  const s = me.staff, open = s?.active && !s.two_step_needed && !s.locked && !s.expired, can = (p: string) => !!open && s.permissions.includes(p), dash = useLoad<Row>(can("dashboard.read") ? "/admin/dashboard" : null), [find, setFind] = useState(""), recount = dash.reload;
  useEffect(() => () => recount(), [at, recount]); // the numbers in the menu are counted again after each page
  const again = <Act className="btn btn-main" run={() => signInAgain()}>Sign in again</Act>;
  if (!s) return <div className="wrap py-16"><Empty title="This page was not found"><Link className="link" href="/">Go to the home page</Link></Empty></div>;
  if (s.locked) return <Closed title="Your staff account is locked">The admin tools are closed for you at the moment. Speak to the person you report to. Only the owner can open your account again.</Closed>;
  if (s.two_step_needed) return <Closed title="Staff tools need two-step sign-in" act={<><Link className="btn btn-main" href="/account/security">Set it up</Link><Act run={() => signInAgain()}>Sign in with a code</Act></>}>Set it up with an authenticator app, or sign in again with your code. Nothing here opens without it.</Closed>;
  if (s.expired) return <Closed title="Please sign in again" act={again}>For safety, a staff sign-in ends after some hours. Your work is saved.</Closed>;
  if (!s.active) return <Closed title="Your access has ended">You have no staff role at the moment. Speak to the person you reported to.</Closed>;
  const mine = DESKS.filter(([, , , needs]) => needs.some(can)), q = dash.data?.queues ?? {}, extra: Record<string, number> = { reviews: (q.mentors ?? 0) + (q.events ?? 0) };
  const nav: NavItem[] = [{ href: "/admin", label: "Dashboard", icon: "home-outline" }, ...mine.map(([slug, label, group, , , queue]) => ({ href: `/admin/${slug}`, label, group: group || undefined, icon: slug === "insights" ? "bar-chart-outline" : undefined, count: extra[slug] ?? (queue ? q[queue] : 0) }))];
  const shown = find ? nav.filter((n) => `${n.label} ${n.group ?? ""}`.toLowerCase().includes(find.toLowerCase())) : nav;
  const top = <div className="mb-3"><p className="px-1 text-[.9rem] text-[#b9c7e6]">{s.owner ? "Owner and Super Admin" : [...new Set(s.roles.map((r: Row) => r.name + (r.office ? `, ${r.office}` : "")))].join(" · ")}</p>{nav.length > 12 && <input type="search" aria-label="Find a page" placeholder="Find a page" className="field mt-3 text-ink" value={find} onChange={(e) => setFind(e.target.value)} />}</div>;
  return <><Idle minutes={s.idle_minutes} /><Area desk title="Admin panel" nav={shown} top={top} icons={ICONS}><Desks.Provider value={{ me, can, dash, nav, mine }}>{children}</Desks.Provider></Area></>;
}
/** Signs a person out after some minutes without a touch or a key, in every open tab. A minute before, it asks. */
function Idle({ minutes }: { minutes?: number }) {
  const [left, setLeft] = useState<number | null>(null);
  useEffect(() => {
    if (!minutes) return;
    const KEY = "active_at", mark = () => localStorage.setItem(KEY, String(Date.now()));
    let last = 0;
    const seen = () => { if (Date.now() - last > 5000) { last = Date.now(); mark(); } };
    mark();
    const events = ["pointerdown", "keydown", "scroll", "touchstart"]; events.forEach((e) => addEventListener(e, seen, { passive: true, capture: true }));
    const timer = setInterval(() => {
      const rest = Math.round((Number(localStorage.getItem(KEY)) + minutes * 60_000 - Date.now()) / 1000);
      if (rest <= 0) { clearInterval(timer); void signInAgain("&idle=1"); }
      setLeft(rest <= 60 && rest > 0 ? rest : null);
    }, 1000);
    return () => { clearInterval(timer); events.forEach((e) => removeEventListener(e, seen, { capture: true })); };
  }, [minutes]);
  return <Modal open={left !== null} onClose={() => { localStorage.setItem("active_at", String(Date.now())); setLeft(null); }} title="Are you still there?"><p>We sign you out in {left} seconds, so that nobody else can use this screen.</p><button type="button" className="btn btn-main mt-4" autoFocus onClick={() => { localStorage.setItem("active_at", String(Date.now())); setLeft(null); }}>Stay signed in</button></Modal>;
}
/** The first steps of the owner: a way back in, then the CEO. */
function OwnerSteps() {
  const codes = useLoad("/me/recovery-codes"), inv = useLoad("/admin/staff-invitations"), few = codes.data && codes.data.left < 3, no = inv.data?.no_ceo;
  if (!few && !no) return null;
  return <section className={`mb-5 grid gap-4 ${few && no ? "md:grid-cols-2" : ""}`}>{few && <div className="card flex flex-col items-start gap-2"><h2 className="!text-[1.1rem]">Keep a way back in</h2><p className="text-soft">You are the only owner. Make recovery codes and keep them on paper, in case you lose your phone.</p><Link className="btn btn-main btn-small mt-auto" href="/account/security">{codes.data!.left ? "Make new codes" : "Make recovery codes"}</Link></div>}{no && <div className="card flex flex-col items-start gap-2"><h2 className="!text-[1.1rem]">Invite your CEO</h2><p className="text-soft">They get a link by email, choose a password and set up two-step sign-in. After that, invite the rest of the team.</p><Link className="btn btn-main btn-small mt-auto" href="/admin/access">Send an invitation</Link></div>}</section>;
}
/** The work a person does most, if their role opens it. */
const QUICK: [slug: string, label: string, icon: string][] = [["access", "Invite someone", "add-circle-outline"], ["opportunities/new", "Add an opportunity", "document-text-outline"], ["support", "Answer questions", "help-buoy-outline"], ["verification", "Check a company", "shield-checkmark-outline"], ["insights", "See the insights", "bar-chart-outline"]];
function Dashboard({ from: l, nav, me, can }: { from: ReturnType<typeof useLoad<Row>>; nav: NavItem[]; me: Row; can: AdminProps["can"] }) {
  const waiting = nav.filter((n) => n.count).sort((a, b) => b.count! - a.count!), news = useLoad<Row[]>(can("workforce.read") ? "/admin/announcements" : null), tasks = useLoad<PageOf>(can("workforce.read") ? "/admin/tasks?mine=true&size=10" : null), charts = useLoad<Row>(can("dashboard.read") ? "/admin/insights?part=growth&part=listings&part=app&part=money" : null);
  const quick = QUICK.filter(([slug]) => nav.some((n) => n.href === `/admin/${slug.split("/")[0]}`)).slice(0, 4), c = charts.data, [today] = useState(() => new Date().toLocaleDateString("en-ZA", { weekday: "long", day: "numeric", month: "long" }));
  return <><Hero over={today} title={`Hello, ${me.display_name.split(" ")[0]}`} quick={quick.map(([slug, label, icon]) => [`/admin/${slug}`, label, icon])}>{l.data?.countries && `Your offices look after ${l.data.countries.length ? new Intl.ListFormat("en").format(l.data.countries.map(country)) : "no countries yet"}. You see the work of these countries only.`}</Hero>
    {me.staff.owner && <OwnerSteps />}{news.data?.slice(0, 2).map((a) => <div key={a.id} className="mb-5"><Note title={a.title}>{a.body}</Note></div>)}
    {!can("dashboard.read") ? <ul className="rows max-w-xl">{nav.slice(1).map((n) => <li key={n.href}><Link className="block py-3 font-medium hover:underline" href={n.href}>{n.label}</Link></li>)}</ul> : <View from={l}>{(d) => { const n = d.numbers, h = d.health, watched = Object.keys(h).length > 0, bad = Object.entries({ failed_emails: "emails failed", late_emails: "emails are late", failing_imports: "imports are failing", failed_webhooks: "partner messages failed" }).filter(([k]) => h[k]), late = [d.queues.tickets_late && plural(d.queues.tickets_late, "question is", "questions are") + " past the reply time", d.queues.inbox_late && plural(d.queues.inbox_late, "contact message is", "contact messages are") + " late"].filter(Boolean);
      const fresh = (k: string) => n[k] ? { note: `${count(n[k])} new this week`, tone: "good" as const } : { note: "None new this week" };
      return <><dl className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {"people" in n && <Stat label="People" value={count(n.people)} {...fresh("new_people")} rows={c?.people?.points} of="n" href="/admin/users" />}{"organisations" in n && <Stat label="Businesses and bodies" value={count(n.organisations)} {...fresh("new_organisations")} rows={c?.organisations?.points} of="n" href="/admin/organisations" />}
        <Stat label="Open opportunities" value={count(n.open_opportunities)} note={`${count(n.verified_opportunities)} checked by a person${n.stale_opportunities ? `, ${count(n.stale_opportunities)} not checked for 14 days` : ""}`} rows={c?.opportunities?.points} of="n" href={can("opps.edit") ? "/admin/opportunities" : undefined} />
        <Stat label="Waiting for you" value={count(waiting.reduce((t, x) => t + x.count!, 0))} note={late.length ? late.join(", ") : "Nothing is late"} tone={late.length ? "bad" : "plain"} /></dl>
      <div className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
        {c && <Panel title={c.people || c.organisations ? "New members" : "Opportunities published"} intro="The last 30 days" side={<Link className="link text-[.925rem]" href="/admin/insights">All insights</Link>}>{c.people || c.organisations ? <Lines label="New members each day" rows={(c.people ?? c.organisations).points.map((x: Row, i: number) => ({ day: x.day, people: c.people?.points[i].n, organisations: c.organisations?.points[i].n }))} series={[...(c.people ? [{ key: "people", label: "People" }] : []), ...(c.organisations ? [{ key: "organisations", label: "Businesses" }] : [])]} /> : <Lines label="Opportunities published each day" rows={c.opportunities.points} series={[{ key: "n", label: "published" }]} />}</Panel>}
        <Panel title="Work that waits" intro="The fullest list first"><Bars empty="Every queue is empty. Well done." rows={waiting.slice(0, 8).map((x) => ({ key: x.href, label: x.label, value: x.count!, href: x.href }))} /></Panel></div>
      {(c?.usage || c?.money) && <div className="mt-5 grid gap-5 xl:grid-cols-2">
        {c.usage && <Panel title="Active members" intro={`${count(c.usage.today)} today, ${count(c.usage.week)} this week, ${count(c.usage.month)} this month`} side={<Link className="link text-[.925rem]" href="/admin/insights/app">App use</Link>}><Lines label="Active members each day" rows={c.usage.points} series={[{ key: "active", label: "All members" }, { key: "merchants", label: "Of them, in a business" }]} /></Panel>}
        {c.money && <Panel title={c.money[0] ? `Received in ${c.money[0].currency}` : "Money received"} intro={c.money[0] ? `${money(c.money[0].total / 100, c.money[0].currency)} in the last 30 days` : "The last 30 days"} side={<Link className="link text-[.925rem]" href="/admin/insights/money">Revenue</Link>}>{c.money[0] ? <Lines label="Money received each day" rows={c.money[0].points.map((x: Row) => ({ day: x.day, n: x.n / 100 }))} series={[{ key: "n", label: "received" }]} /> : <p className="text-soft">No online payment has come in yet. Test payments are never counted.</p>}</Panel>}</div>}
      <div className="mt-5 grid gap-5 lg:grid-cols-2 2xl:grid-cols-3">
        {c && <Panel title="Open opportunities by kind"><Bars rows={c.opportunities_by_category.map((x: Row) => ({ key: x.category, label: CATEGORY[x.category] ?? words(x.category), value: x.n }))} /></Panel>}
        {c?.people_by_country && <Panel title="Where people live"><Bars rows={c.people_by_country.slice(0, 6).map((x: Row) => ({ key: x.code, label: country(x.code), value: x.n }))} /></Panel>}
        <Panel title="Your tasks" side={can("workforce.read") && <Link className="link text-[.925rem]" href="/admin/tasks">All tasks</Link>}>{tasks.data?.items.length ? <ul className="rows">{tasks.data.items.map((t) => <li key={t.id} className="flex justify-between gap-3 py-3"><Link className="font-medium hover:underline" href="/admin/tasks">{t.title}</Link>{t.priority === "high" && <Badge tone="bad">High</Badge>}</li>)}</ul> : <p className="text-soft">Nothing for you to do.</p>}</Panel>
        {watched && <Panel title="System">{!!h.no_email_service && <p className="mb-3 flex items-start gap-2"><Icon name="alert-circle-outline" className="size-6 shrink-0 text-bad" /><span>No email service is connected, so invitations and notices are not sent by email.</span></p>}{bad.length ? <Note tone="bad">{bad.map(([k, t]) => `${h[k]} ${t}`).join(", ")}. <Link className="link" href="/admin/health">See details</Link></Note> : <p className="flex items-center gap-2"><Icon name="checkmark-circle-outline" className="size-6 text-good" />{h.no_email_service ? "Imports" : "Emails, imports"} and partner messages are working.</p>}</Panel>}</div></>; }}</View>}</>;
}
/** Every page of a staff desk uses these helpers to send and refresh. */
export function useSend(...reload: (() => void)[]) { const { api } = useApp(); return (method: string, path: string, body?: Row) => api(path, { method, body }).then((r) => { reload.forEach((f) => f()); return r; }); }
