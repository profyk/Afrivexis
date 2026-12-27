"use client";
import { useState, type ReactNode } from "react";
import { CATEGORY, count, day, INVESTOR, money, ORG_KIND, words, type Row } from "@afrivexis/shared";
import { Head } from "@afrivexis/ui/area";
import { Bars, Lines, Panel, Stat } from "@afrivexis/ui/charts";
import { useLoad, View } from "@afrivexis/ui/client";
import { country, Tabs, type AdminProps } from "./admin";

const PERIOD = { "30": "30 days", "90": "3 months", "365": "12 months" };
const BEFORE = { "30": "the 30 days before", "90": "the 13 weeks before", "365": "the 12 months before" };
type Days = keyof typeof PERIOD;
export const LEVEL = ["Not checked yet", "Level 1", "Level 2", "Level 3", "Level 4"];
const PARTS = { growth: "Members", app: "App use", merchants: "Merchants", investors: "Investors", money: "Revenue", security: "Security", listings: "Opportunities", help: "Help desk" };
export type Part = keyof typeof PARTS;
const DEVICE: Record<string, string> = { app: "The phone app", phone: "The website on a phone", computer: "The website on a computer" };
const WATCHED: Record<string, string> = {
  "staff.contact_revealed": "Someone’s contact details were shown", "file.opened": "A private file was opened", "support_access.requested": "Asked to see a business’s records", "support_access.viewed": "Looked at a business’s records",
  "user.suspended": "An account was put on hold", "staff.role_granted": "A role was given", "staff.role_ended": "A role was ended", "staff.two_step_reset": "Two-step sign-in was reset", "staff.locked": "A staff account was locked", "staff.invited": "Someone was invited to the team",
};

/** "12 more than the 30 days before". We say the difference, because a percentage of a small number misleads. */
export const moved = (x: Row, before = BEFORE["30"]) => { const d = x.total - x.before; return d ? `${count(Math.abs(d))} ${d > 0 ? "more" : "fewer"} than ${before}` : `The same as ${before}`; };
export const byCountry = (l: Row[]) => l.map((x) => ({ key: x.code, label: country(x.code), value: x.n }));
const month = (d: string) => new Date(`${d}T12:00:00Z`).toLocaleDateString("en-ZA", { month: "short", year: "numeric" });
const short = (n: number) => new Intl.NumberFormat("en-ZA", { notation: "compact", maximumFractionDigits: 1 }).format(n);
/** From new ones in each period to how many there were in all. */
const grown = (x: Row) => { let n = x.start; return x.points.map((p: Row) => ({ day: p.day, n: (n += p.n) })); };
const steps = (list: [string, number][]) => list.map(([label, value]) => ({ key: label, label, value }));
const Stats = ({ children }: { children: ReactNode }) => <dl className="mb-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{children}</dl>;
const Grid = ({ children }: { children: ReactNode }) => <div className="grid gap-5 xl:grid-cols-2">{children}</div>;

type Props = { d: Row; when: (x: string) => string; each: string; before: string; span: string };
const VIEWS: Record<Part, (p: Props) => ReactNode> = {
  growth: Growth, app: AppUse, merchants: Merchants, investors: Investors, money: Revenue, security: Safety, listings: Listings, help: Help,
};

/** The charts of one subject, with a choice of period. Used on Insights and on the page of that subject. */
export function Charts({ part, tabs }: { part: Part; tabs?: (open: Part[]) => ReactNode }) {
  const [days, set] = useState<string>("30"), l = useLoad(`/admin/insights?days=${days}&part=${part}`), Body = VIEWS[part];
  return <View from={l}>{(d) => {
    const when = d.unit === "month" ? month : d.unit === "week" ? (x: string) => `Week of ${day(x)}` : day;
    return <><div className="flex flex-wrap items-start justify-between gap-x-6">{tabs?.(d.parts)}<Tabs label="Period" value={days} set={set} items={PERIOD} /></div>
      {d.parts.includes(part) ? <Body d={d} when={when} each={`each ${d.unit}`} before={BEFORE[days as Days]} span={PERIOD[days as Days]} /> : <p>Your role does not include these numbers.</p>}</>;
  }}</View>;
}

export function Insights({ path, can }: AdminProps) {
  const first: Part = can("insights.read") || can("users.find") || can("orgs.find") ? "growth" : can("finance.read") ? "money" : "listings";
  const [part, show] = useState<Part>(path[0] && path[0] in PARTS ? path[0] as Part : first);
  const tabs = (open: Part[]) => <Tabs label="Subject" value={part} set={(p) => show(p as Part)} items={Object.fromEntries(Object.entries(PARTS).filter(([k]) => open.includes(k as Part)))} />;
  return <><Head title="Insights" intro="Counted from our own records. Nothing here is an estimate." /><Charts part={part} tabs={tabs} /></>;
}

function Growth({ d, when, each, before, span }: Props) {
  const both = [...(d.people ? [{ key: "people", label: "People" }] : []), ...(d.organisations ? [{ key: "organisations", label: "Businesses" }] : [])];
  const join = (a?: Row[], b?: Row[]) => (a ?? b)!.map((x, i) => ({ day: x.day, people: a?.[i].n, organisations: b?.[i].n }));
  const s = d.steps;
  return <><Stats>
    {d.people && <><Stat label="People in all" value={count(d.people.start + d.people.total)} note="Everyone who ever joined" /><Stat label={`Joined in ${span}`} value={count(d.people.total)} note={moved(d.people, before)} rows={d.people.points} of="n" /></>}
    {d.organisations && <><Stat label="Businesses in all" value={count(d.organisations.start + d.organisations.total)} note="Everyone who ever opened one" /><Stat label={`Opened in ${span}`} value={count(d.organisations.total)} note={moved(d.organisations, before)} rows={d.organisations.points} of="n" /></>}</Stats>
    <Grid><Panel title="New members" intro={`People and businesses, ${each}`}><Lines label={`New members ${each}`} when={when} rows={join(d.people?.points, d.organisations?.points)} series={both} /></Panel>
      <Panel title="Members in all" intro="How the total grew"><Lines label="Members in all" when={when} rows={join(d.people && grown(d.people), d.organisations && grown(d.organisations))} series={both} /></Panel>
      {s && <Panel title="How far people get" intro="Everyone who has an account today"><Bars rows={steps([["Joined", s.joined], ["Finished their profile", s.profile], ["Belong to a business", s.business], ["Their business is checked at level 2 or higher", s.checked]])} /></Panel>}
      {d.organisations_by_level && <Panel title="Businesses by check" intro="How well we know who they are"><Bars rows={d.organisations_by_level.map((x: Row) => ({ key: String(x.level), label: LEVEL[x.level], value: x.n }))} /></Panel>}
      {d.people_by_country && <Panel title="People by country"><Bars rows={byCountry(d.people_by_country)} /></Panel>}{d.organisations_by_country && <Panel title="Businesses by country"><Bars rows={byCountry(d.organisations_by_country)} /></Panel>}</Grid></>;
}

function AppUse({ d, when, each }: Props) {
  const u = d.usage, busiest = each === "each day" ? "Members who opened Afrivexis that day" : `The busiest day of ${each}`, from = u.since ? ` Counted since ${day(u.since)}.` : " The count starts today.";
  return <><Stats>
    <Stat label="Used it today" value={count(u.today)} note={`Of ${count(u.members)} members`} rows={u.points} of="active" /><Stat label="In the last 7 days" value={count(u.week)} /><Stat label="In the last 30 days" value={count(u.month)} />
    <Stat label="Went quiet" value={count(u.quiet)} note="Came last month, but not in the last 30 days" /></Stats>
    <Grid><Panel title="Active members" intro={busiest + "." + from} className="xl:col-span-2"><Lines label={`Active members ${each}`} when={when} rows={u.points} series={[{ key: "active", label: "All members" }, { key: "merchants", label: "Of them, in a business" }]} /></Panel>
      <Panel title="The app and the website" intro="Members who used each one"><Lines label={`Members on the app and the website ${each}`} when={when} rows={u.points} series={[{ key: "app", label: "The phone app" }, { key: "web", label: "The website" }]} /></Panel>
      <Panel title="What people use" intro="The last 30 days. Someone who uses two counts in both"><Bars rows={d.devices.map((x: Row) => ({ key: x.kind, label: DEVICE[x.kind], value: x.n }))} /></Panel>
      <Panel title="Phones with notifications on" intro={`${count(d.phones.people)} members switched them on`}><Bars rows={steps([["Android", d.phones.android], ["iPhone", d.phones.ios]])} empty="Nobody has the app with notifications on yet." /></Panel></Grid></>;
}

function Merchants({ d, when, each, before, span }: Props) {
  const m = d.merchants, s = d.merchant_steps;
  return <><Stats>
    <Stat label="Merchants now" value={count(s.opened)} note="Businesses with an open account" /><Stat label={`New in ${span}`} value={count(m.total)} note={moved(m, before)} rows={m.points} of="n" />
    <Stat label="Checked by us" value={count(s.checked)} note="Level 2 or higher" /><Stat label="Pay for a plan" value={count(s.paying)} note="Plans that staff gave are not counted" /></Stats>
    <Grid><Panel title="New merchants" intro={`Accounts opened, ${each}`}><Lines label={`New merchants ${each}`} when={when} rows={m.points} series={[{ key: "n", label: "opened" }]} /></Panel>
      <Panel title="Merchants in all" intro="How the total grew"><Lines label="Merchants in all" when={when} rows={grown(m)} series={[{ key: "n", label: "in all" }]} /></Panel>
      <Panel title="How far merchants get" intro="Everyone with an open account today"><Bars rows={steps([["Opened an account", s.opened], ["Have a public page", s.published], ["Checked at level 2 or higher", s.checked], ["Asked for or gave a quotation", s.trading], ["Pay for a plan", s.paying]])} /></Panel>
      <Panel title="What kind they are"><Bars rows={d.merchants_by_kind.map((x: Row) => ({ key: x.kind, label: x.kind === "international" ? "From outside Africa" : ORG_KIND[x.kind as keyof typeof ORG_KIND] ?? words(x.kind), value: x.n }))} /></Panel>
      <Panel title="Industries" intro="The eight largest. A merchant can be in several" className="xl:col-span-2"><Bars rows={d.merchants_by_sector.map((x: Row) => ({ key: x.name, label: x.name, value: x.n }))} empty="No merchant has chosen an industry yet." /></Panel></Grid></>;
}

function Investors({ d, when, each, before, span }: Props) {
  const s = d.investor_steps, sum = (k: string) => d.introductions.reduce((n: number, x: Row) => n + x[k], 0);
  return <><Stats>
    <Stat label="Investor pages" value={count(s.pages)} note={`${count(s.published)} public, ${count(s.checked)} checked by us`} /><Stat label={`New in ${span}`} value={count(d.investors.total)} note={moved(d.investors, before)} rows={d.investors.points} of="n" />
    <Stat label="Business cases" value={count(d.raising.cases)} note={`${count(d.raising.published)} can be seen by investors`} /><Stat label={`Introductions asked in ${span}`} value={count(sum("asked"))} note={`${count(sum("accepted"))} accepted`} rows={d.introductions} of="asked" /></Stats>
    <Grid><Panel title="Introductions" intro={`Between investors and businesses, ${each}`} className="xl:col-span-2"><Lines label={`Introductions asked and accepted ${each}`} when={when} rows={d.introductions} series={[{ key: "asked", label: "Asked" }, { key: "accepted", label: "Accepted" }]} /></Panel>
      <Panel title="New investors" intro={`Pages started, ${each}`}><Lines label={`New investors ${each}`} when={when} rows={d.investors.points} series={[{ key: "n", label: "started" }]} /></Panel>
      <Panel title="Kinds of investor"><Bars rows={d.investors_by_kind.map((x: Row) => ({ key: x.kind, label: INVESTOR[x.kind as keyof typeof INVESTOR] ?? words(x.kind), value: x.n }))} empty="No investor has started a page yet." /></Panel></Grid></>;
}

function Revenue({ d, when, each, before, span }: Props) {
  return <>{d.money.map((m: Row) => { const amount = (n: number) => money(n / 100, m.currency), gap = m.total - m.before; return <section key={m.currency} className="mb-5"><h2 className="mb-3">In {m.currency}</h2><Stats>
    <Stat label={`Received in ${span}`} value={amount(m.total)} note={gap ? `${amount(Math.abs(gap))} ${gap > 0 ? "more" : "less"} than ${before}` : `The same as ${before}`} rows={m.points} of="n" /><Stat label="From plans" value={amount(m.plans)} /><Stat label="From invoices" value={amount(m.total - m.plans)} /><Stat label="Paystack’s fee" value={amount(m.fees)} note="Taken off what we receive" /></Stats>
    <Panel title="Money received" intro={`Online payments ${each}, before Paystack’s fee and before refunds`}><Lines label={`Money received in ${m.currency} ${each}`} when={when} rows={m.points.map((x: Row) => ({ day: x.day, n: x.n / 100 }))} series={[{ key: "n", label: "received" }]} show={short} /></Panel></section>; })}
    {!d.money.length && <Panel title="Money received" className="mb-5"><p className="text-soft">No online payment has come in yet. Test payments are never counted.</p></Panel>}
    <Grid><Panel title="Payments" intro={`Started ${each}, and how they ended`}><Lines label={`Payments that worked and failed ${each}`} when={when} rows={d.payments} series={[{ key: "paid", label: "Paid" }, { key: "failed", label: "Failed" }]} /></Panel>
      <Panel title="Members on each plan"><Bars rows={d.plans.map((x: Row) => ({ key: x.code, label: x.name, value: x.n }))} empty="Nobody has a plan yet." /></Panel></Grid></>;
}

function Safety({ d, when, each, span }: Props) {
  const s = d.safety, tried = d.refused.reduce((n: number, x: Row) => n + x.staff + x.members, 0);
  return <><Stats>
    <Stat label="Staff without two-step sign-in" value={count(s.staff_open)} note={s.staff_open ? "They cannot open the admin panel until it is on" : `All ${count(s.staff)} have it on`} tone={s.staff_open ? "bad" : "good"} href="/admin/security" />
    <Stat label="Members with two-step sign-in" value={count(s.members_two_step)} note={`Of ${count(s.members)}. It is their own choice`} />
    <Stat label="Accounts on hold" value={count(s.suspended)} note={`${count(s.locked)} staff accounts are locked`} />
    <Stat label={`Refused in ${span}`} value={count(tried)} note="Someone tried what they may not do" rows={d.refused.map((x: Row) => ({ day: x.day, n: x.staff + x.members }))} of="n" /></Stats>
    <Grid><Panel title="Refused actions" intro={`Stopped by our rules, ${each}. Many in a short time is a reason to look`} className="xl:col-span-2"><Lines label={`Refused actions ${each}`} when={when} rows={d.refused} series={[{ key: "staff", label: "By staff" }, { key: "members", label: "By members" }]} /></Panel>
      <Panel title="What was refused" intro={`The permission they did not have, the last ${span}`}><Bars rows={d.refused_actions.map((x: Row) => ({ key: x.action, label: x.needed ?? words(x.action.replace(/\./g, ": ")), value: x.n }))} empty="Nothing was refused." /></Panel>
      <Panel title="Sensitive work by staff" intro={`Allowed and recorded, the last ${span}`}><Bars rows={d.watched.map((x: Row) => ({ key: x.action, label: WATCHED[x.action] ?? words(x.action), value: x.n }))} empty="None in this period." /></Panel></Grid></>;
}

function Listings({ d, when, each, before, span }: Props) {
  return <><Stats><Stat label={`Published in ${span}`} value={count(d.opportunities.total)} note={moved(d.opportunities, before)} rows={d.opportunities.points} of="n" /><Stat label="Open now" value={count(d.opportunities_by_category.reduce((n: number, x: Row) => n + x.n, 0))} note="Not past the closing date" /></Stats>
    <Grid><Panel title="Opportunities published" intro={`New on the website, ${each}`} className="xl:col-span-2"><Lines label={`Opportunities published ${each}`} when={when} rows={d.opportunities.points} series={[{ key: "n", label: "published" }]} /></Panel>
      <Panel title="Open now, by kind"><Bars rows={d.opportunities_by_category.map((x: Row) => ({ key: x.category, label: CATEGORY[x.category] ?? words(x.category), value: x.n }))} /></Panel><Panel title="Open now, by country"><Bars rows={byCountry(d.opportunities_by_country)} /></Panel></Grid></>;
}

function Help({ d, when, each, before, span }: Props) {
  return <><Stats><Stat label={`Questions in ${span}`} value={count(d.tickets.total)} note={moved(d.tickets, before)} rows={d.tickets.points} of="asked" /><Stat label="Not solved yet" value={count(d.tickets_by_category.reduce((n: number, x: Row) => n + x.n, 0))} note="Open, or waiting for the member" /></Stats>
    <Grid><Panel title="Asked and solved" intro={`Questions at the help desk, ${each}`} className="xl:col-span-2"><Lines label={`Questions asked and solved ${each}`} when={when} rows={d.tickets.points} series={[{ key: "asked", label: "Asked" }, { key: "solved", label: "Solved" }]} /></Panel>
      <Panel title="What they are about" intro="Questions that are not solved yet"><Bars rows={d.tickets_by_category.map((x: Row) => ({ key: x.category, label: words(x.category), value: x.n }))} empty="Every question is solved." /></Panel></Grid></>;
}
