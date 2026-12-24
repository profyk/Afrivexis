"use client";
import dynamic from "next/dynamic";
import Link from "@afrivexis/ui/link";
import { useEffect, useState, type ComponentType, type ReactNode } from "react";
import { count, day, type Field, opts, plural, words, type PageOf, type Row } from "@afrivexis/shared";
import { Area, FormButton, Gate, Head, type NavItem } from "@afrivexis/ui/area";
import { Act, Loading, Modal, useApp, useLoad, View } from "@afrivexis/ui/client";
import { supabase } from "@afrivexis/ui/lib/supabase";
import { Badge, Empty, Note } from "@afrivexis/ui/ui";

export type AdminProps = { can: (p: string) => boolean; path: string[]; me: Row };
export const reason: Field = { name: "note", label: "Reason", kind: "long", required: true, help: "Kept in the audit record." };
export const pick = (name: string, label: string, o: Record<string, string>, extra: Partial<Field> = {}): Field => ({ name, label, kind: "select", options: opts(o), required: true, ...extra });
/** Choices written as plain words: ["to_review", …] becomes labelled options. */
export const say = (...x: string[]) => Object.fromEntries(x.map((k) => [k, words(k)]));
const REGION = new Intl.DisplayNames(["en"], { type: "region" });
export const country = (code: string) => REGION.of(code) ?? code;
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
const DESKS: Desk[] = [
  ["support", "Help desk", "Help desk", ["tickets.handle", "tickets.billing", "compliance.manage"], from(help, "HelpDesk"), "tickets"], ["inbox", "Contact messages", "Help desk", ["inbox.handle"], from(content, "Inbox"), "inbox"],
  ["opportunities", "Opportunities", "Research", ["opps.edit"], from(research, "Opportunities"), "opportunities"], ["sources", "Sources and imports", "Research", ["sources.edit"], from(research, "Sources")], ["reports", "Reported problems", "Research", ["corrections.handle", "reports.handle"], from(research, "Reports"), "reports"], ["verification", "Company checks", "Research", ["verify.decide"], from(research, "Verification"), "verification"],
  ["diligence", "Due diligence", "Checks", ["diligence.do"], from(checks, "Diligence"), "diligence"], ["safety", "Safety", "Checks", ["reports.handle"], from(checks, "Safety")], ["campaigns", "Campaigns", "Checks", ["content.publish"], from(checks, "Campaigns")], ["stories", "Tutorials, news and pictures", "Checks", ["content.publish"], from(() => import("./admin-stories"), "Stories"), "stories"], ["products", "Offers to check", "Checks", ["content.publish"], from(() => import("./admin-products"), "Products"), "products"], ["transport", "Transport papers", "Checks", ["verify.decide"], from(() => import("./admin-transport"), "Transport"), "transport"], ["extractives", "Mining, oil and gas", "Checks", ["verify.decide"], from(() => import("./admin-extractives"), "Extractives"), "extractives"], ["farming", "Farm papers", "Checks", ["verify.decide"], from(() => import("./admin-farming"), "Farming"), "farming"], ["projects", "Jobs and cases", "Checks", ["projects.check"], from(() => import("./admin-projects"), "Projects"), "projects"], ["showcases", "Sites and finished work", "Checks", ["content.publish"], from(() => import("./admin-projects"), "Showcases"), "showcases"], ["reviews", "Mentors and events", "Checks", ["content.publish"], from(checks, "Reviews"), "mentors"], ["results", "Results and impact", "Checks", ["impact.record"], from(checks, "Results")],
  ["users", "People", "Members", ["users.find"], from(people, "Users")], ["organisations", "Organisations", "Members", ["orgs.find"], from(people, "Organisations")], ["cases", "Cases and appeals", "Members", ["cases.read", "institutions.approve"], from(people, "Cases"), "cases"],
  ["finance", "Money overview", "Money", ["finance.read"], from(() => import("./admin-finance"), "Finance")], ["invoices", "Invoices", "Money", ["finance.read", "billing.details"], from(() => import("./admin-invoices"), "Invoices"), "invoices"], ["plans", "Plans and prices", "Money", ["plans.manage"], from(setup, "Plans")], ["sponsored", "Sponsored places", "Money", ["sponsor.manage"], from(setup, "Sponsored")],
  ["regions", "Africa by region", "Offices and team", ["office.dashboard"], from(team, "Regions")], ["offices", "Offices", "Offices and team", ["workforce.read"], from(team, "Offices")], ["workforce", "Workforce", "Offices and team", ["workforce.read"], from(team, "Staff")], ["tasks", "Tasks", "Offices and team", ["workforce.read"], from(team, "Tasks")], ["announcements", "Announcements", "Offices and team", ["workforce.read"], from(team, "Announcements")], ["partners", "Partners", "Offices and team", ["partners.manage"], from(team, "Partners")],
  ["access", "Invitations and access", "Admin access", ["staff.manage", "staff.invite", "audit.read"], from(access, "Access")], ["roles", "Roles", "Admin access", ["workforce.read"], from(access, "Roles")], ["security", "Sign-in security", "Admin access", ["security.read"], from(access, "Security")],
  ["content", "Pages, lessons and legal", "Website and email", ["content.edit"], from(content, "Content"), "pages"], ["gaps", "Gaps to fill", "Website and email", ["gaps.edit"], from(() => import("./admin-gaps"), "Gaps")], ["site", "Website wording", "Website and email", ["site.edit"], from(content, "Wording"), "wording"], ["notices", "Notices and redirects", "Website and email", ["site.edit"], from(content, "Notices")], ["languages", "Languages", "Website and email", ["site.edit"], from(content, "Languages")], ["email", "Email design", "Website and email", ["email.manage"], from(() => import("./admin-email"), "Email")],
  ["trade", "Trade rules", "Law and control", ["rules.manage"], from(() => import("./admin-trade"), "Trade")], ["compliance", "Legal and compliance", "Law and control", ["compliance.manage", "legal.publish"], from(checks, "Compliance")], ["audit", "Audit record", "Law and control", ["audit.read"], from(checks, "Audit")],
  ["features", "Features", "Set-up", ["flags.manage"], from(setup, "Features")], ["sectors", "Industries", "Set-up", ["taxonomy.edit"], from(() => import("./admin-industries"), "Industries")], ["industry-facts", "Industry facts", "Law and control", ["rules.manage"], from(() => import("./admin-industries"), "IndustryFacts")], ["readiness", "Tender papers list", "Set-up", ["content.edit"], from(setup, "ReadinessItems")], ["countries", "Countries", "Set-up", ["country.manage"], from(setup, "Countries")], ["health", "System health", "Set-up", ["integrations.read"], from(checks, "Health")],
];

export function Admin({ path }: { path: string[] }) { return <Gate>{(me) => <Inside me={me} path={path} />}</Gate>; }
/** Signs out on this device and comes back to the same page after signing in. */
const signInAgain = async (why = "") => { await supabase().auth.signOut({ scope: "local" }); location.assign(`/sign-in?next=${encodeURIComponent(location.pathname)}${why}`); };
const Closed = ({ title, children, act }: { title: string; children: ReactNode; act?: ReactNode }) => <div className="wrap max-w-2xl py-16"><h1 className="!text-[1.6rem]">{title}</h1><p className="mt-2 text-soft">{children}</p>{act && <div className="mt-5 flex flex-wrap gap-2">{act}</div>}</div>;
function Inside({ me, path }: { me: Row; path: string[] }) {
  const s = me.staff, open = s?.active && !s.two_step_needed && !s.locked && !s.expired, can = (p: string) => !!open && s.permissions.includes(p), dash = useLoad<Row>(can("dashboard.read") ? "/admin/dashboard" : null), [find, setFind] = useState("");
  const again = <Act className="btn btn-main" run={() => signInAgain()}>Sign in again</Act>;
  if (!s) return <div className="wrap py-16"><Empty title="This page was not found"><Link className="link" href="/">Go to the home page</Link></Empty></div>;
  if (s.locked) return <Closed title="Your staff account is locked">The admin tools are closed for you at the moment. Speak to the person you report to. Only the owner can open your account again.</Closed>;
  if (s.two_step_needed) return <Closed title="Staff tools need two-step sign-in" act={<><Link className="btn btn-main" href="/account/security">Set it up</Link><Act run={() => signInAgain()}>Sign in with a code</Act></>}>Set it up with an authenticator app, or sign in again with your code. Nothing here opens without it.</Closed>;
  if (s.expired) return <Closed title="Please sign in again" act={again}>For safety, a staff sign-in ends after some hours. Your work is saved.</Closed>;
  if (!s.active) return <Closed title="Your access has ended">You have no staff role at the moment. Speak to the person you reported to.</Closed>;
  const mine = DESKS.filter(([, , , needs]) => needs.some(can)), q = dash.data?.queues ?? {}, extra: Record<string, number> = { reviews: (q.mentors ?? 0) + (q.events ?? 0) };
  const nav: NavItem[] = [{ href: "/admin", label: "Dashboard" }, ...mine.map(([slug, label, group, , , queue]) => ({ href: `/admin/${slug}`, label, group, count: extra[slug] ?? (queue ? q[queue] : 0) }))];
  const shown = find ? nav.filter((n) => `${n.label} ${n.group ?? ""}`.toLowerCase().includes(find.toLowerCase())) : nav, Body = mine.find(([slug]) => slug === path[0])?.[4];
  const top = <div className="mb-3"><p className="text-[.925rem] text-soft">{s.owner ? "Owner and Super Admin" : [...new Set(s.roles.map((r: Row) => r.name + (r.office ? `, ${r.office}` : "")))].join(" · ")}</p>{nav.length > 12 && <input type="search" aria-label="Find a page" placeholder="Find a page" className="field mt-3 hidden lg:block" value={find} onChange={(e) => setFind(e.target.value)} />}</div>;
  return <><Idle minutes={s.idle_minutes} /><Area title="Admin panel" nav={shown} top={top}>{!path.length ? <Dashboard from={dash} nav={nav} me={me} can={can} /> : Body ? <Body can={can} path={path.slice(1)} me={me} /> : <Empty title="Your role does not include this page"><Link className="link" href="/admin">Back to the dashboard</Link></Empty>}</Area></>;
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
  return <section className="mb-8 grid gap-4 md:grid-cols-2">{few && <div className="card flex flex-col items-start gap-2"><h2 className="!text-[1.1rem]">Keep a way back in</h2><p className="text-soft">You are the only owner. Make recovery codes and keep them on paper, in case you lose your phone.</p><Link className="btn btn-main btn-small mt-auto" href="/account/security">{codes.data!.left ? "Make new codes" : "Make recovery codes"}</Link></div>}{no && <div className="card flex flex-col items-start gap-2"><h2 className="!text-[1.1rem]">Invite your CEO</h2><p className="text-soft">They get a link by email, choose a password and set up two-step sign-in. After that, invite the rest of the team.</p><Link className="btn btn-main btn-small mt-auto" href="/admin/access">Send an invitation</Link></div>}</section>;
}
const NUMBERS: [key: string, label: string, fresh?: string][] = [["people", "People", "new_people"], ["organisations", "Organisations", "new_organisations"], ["open_opportunities", "Open opportunities"], ["verified_opportunities", "Checked by a person"], ["stale_opportunities", "Not checked for 14 days"]];
function Dashboard({ from: l, nav, me, can }: { from: ReturnType<typeof useLoad<Row>>; nav: NavItem[]; me: Row; can: AdminProps["can"] }) {
  const waiting = nav.filter((n) => n.count), news = useLoad<Row[]>(can("workforce.read") ? "/admin/announcements" : null), tasks = useLoad<PageOf>(can("workforce.read") ? "/admin/tasks?mine=true&size=10" : null);
  return <><Head title={`Hello, ${me.display_name.split(" ")[0]}`} intro={l.data?.countries ? `Your offices look after ${l.data.countries.length ? new Intl.ListFormat("en").format(l.data.countries.map(country)) : "no countries yet"}. You see the work of these countries only.` : undefined} />{me.staff.owner && <OwnerSteps />}{news.data?.slice(0, 2).map((a) => <div key={a.id} className="mb-5"><Note title={a.title}>{a.body}</Note></div>)}
    {!can("dashboard.read") ? <ul className="rows max-w-xl">{nav.slice(1).map((n) => <li key={n.href}><Link className="block py-3 font-medium hover:underline" href={n.href}>{n.label}</Link></li>)}</ul> : <View from={l}>{(d) => { const n = d.numbers, h = d.health, watched = Object.keys(h).length > 0, bad = Object.entries({ failed_emails: "emails failed", late_emails: "emails are late", failing_imports: "imports are failing", failed_webhooks: "partner messages failed" }).filter(([k]) => h[k]); return <>
    <dl className="grid grid-cols-2 gap-3 xl:grid-cols-5">{NUMBERS.filter(([k]) => k in n).map(([k, label, fresh]) => <div key={k} className="card flex flex-col-reverse justify-end"><dt className="text-[.95rem] text-soft">{label}{!!fresh && !!n[fresh] && <span className="block font-semibold text-good">{n[fresh]} new this week</span>}</dt><dd className="font-head text-[1.7rem] font-semibold tabular-nums">{count(n[k])}</dd></div>)}</dl>
    <div className="mt-10 grid gap-10 xl:grid-cols-2"><section><h2>Waiting for you</h2>{!!d.queues.tickets_late && <p className="mt-2 font-semibold text-bad">{plural(d.queues.tickets_late, "question is", "questions are")} past the reply time.</p>}{!!d.queues.inbox_late && <p className="mt-2 font-semibold text-bad">{plural(d.queues.inbox_late, "contact message is", "contact messages are")} late.</p>}{waiting.length ? <ul className="rows mt-2">{waiting.map((x) => <li key={x.href}><Link href={x.href} className="flex justify-between gap-3 py-3 font-medium hover:underline">{x.label}<Badge tone="warn">{x.count}</Badge></Link></li>)}</ul> : <p className="mt-2 text-soft">Every queue is empty.</p>}</section>
    <section><h2>Your tasks</h2>{tasks.data?.items.length ? <ul className="rows mt-2">{tasks.data.items.map((t) => <li key={t.id} className="flex justify-between gap-3 py-3"><Link className="font-medium hover:underline" href="/admin/tasks">{t.title}</Link>{t.priority === "high" && <Badge tone="bad">High</Badge>}</li>)}</ul> : <p className="mt-2 text-soft">Nothing for you to do.</p>}</section></div>
    {!!d.trend.length && <section className="mt-10"><h2>New people each day</h2><Days rows={d.trend} /></section>}
    {watched && <section className="mt-10"><h2>System</h2>{bad.length ? <div className="mt-2"><Note tone="bad">{bad.map(([k, t]) => `${h[k]} ${t}`).join(", ")}. <Link className="link" href="/admin/health">See details</Link></Note></div> : <p className="mt-2 text-soft">Emails, imports and partner messages are working.</p>}</section>}</>; }}</View>}</>;
}
/** One bar a day, with the numbers in a table for anyone who needs them. */
function Days({ rows }: { rows: Row[] }) {
  const top = Math.max(1, ...rows.map((r) => r.people)), w = 600 / rows.length, last = rows.at(-1);
  if (!last) return null;
  return <><svg viewBox="0 0 600 132" className="mt-3 w-full max-w-3xl" role="img" aria-label={`New people each day from ${day(rows[0].day)} to ${day(last.day)}. Highest ${top}.`}><line x1="0" x2="600" y1="110" y2="110" className="stroke-edge" />{rows.map((r, i) => { const h = (r.people / top) * 96; return <g key={r.day}><rect x={i * w} y="0" width={w} height="110" fill="transparent"><title>{`${day(r.day)}: ${r.people}`}</title></rect>{r.people > 0 && <rect x={i * w + 1} y={110 - h} width={Math.max(2, w - 2)} height={h} rx="2" className="fill-blue" pointerEvents="none" />}</g>; })}<text x="0" y="127" fontSize="13" className="fill-soft">{day(rows[0].day)}</text><text x="600" y="127" fontSize="13" className="fill-soft" textAnchor="end">{day(last.day)}</text></svg><details><summary className="link inline-block py-1">See every day</summary><table className="table mt-2 max-w-md"><thead><tr><th scope="col">Day</th><th scope="col">People</th><th scope="col">Organisations</th></tr></thead><tbody>{[...rows].reverse().map((r) => <tr key={r.day}><td>{day(r.day)}</td><td>{r.people}</td><td>{r.organisations}</td></tr>)}</tbody></table></details></>;
}
/** Every page of a staff desk uses these helpers to send and refresh. */
export function useSend(...reload: (() => void)[]) { const { api } = useApp(); return (method: string, path: string, body?: Row) => api(path, { method, body }).then((r) => { reload.forEach((f) => f()); return r; }); }
