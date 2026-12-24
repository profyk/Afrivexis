"use client";
import { useSearchParams } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError, day, money, type Row } from "@afrivexis/shared";
import { Head } from "./area";
import { Act, Loading, useApp, useLoad, View } from "./client";
import { Input } from "./form";
import Link from "./link";
import { Badge, Empty, Facts, Note } from "./ui";

const rand = (minor: number) => money(minor / 100, "ZAR");
/** Leaves for the payment page of Paystack. */
export const goPay = (url: string) => { const u = new URL(url); if (u.protocol !== "https:" && u.hostname !== "localhost") throw new ApiError(0, "address", "The payment page did not open. Please try again."); location.assign(url); };
export const TestNote = () => <Note tone="warn" title="Test mode">No real money moves. Use a test card.</Note>;
const EVERY = { month: "month", year: "year" } as Record<string, string>;
const SAFE = "You type your card or bank details on the page of Paystack, our payment partner. We never see your card number.";

/** `from` is the address that answers with the plan, and `act` the one that changes it. */
export function PlanPage({ from, act, invoices, edit = true, used }: { from: string; act: string; invoices: string; edit?: boolean; used?: (x: Row, d: Row) => ReactNode }) {
  const l = useLoad(from);
  return <><Head title="Plan" /><View from={l}>{(d) => { const p = d.pay, free = !d.plan.price_minor && d.plan.price_minor !== null; return <>
    {p.test && p.selling && <div className="mb-6"><TestNote /></div>}
    {p.open_invoice && <div className="mb-6"><Note tone="warn" title={`Invoice ${p.open_invoice.number} is waiting for payment`}><p>{rand(p.open_invoice.left_minor)}. Pay by {day(p.open_invoice.until)} to keep your plan.{p.paid?.auto_renew && " We try your saved card by ourselves."}</p><Link className="btn btn-main btn-small mt-3" href={`${invoices}/${p.open_invoice.id}`}>Open the invoice</Link></Note></div>}
    <section className="card max-w-3xl"><div className="flex flex-wrap items-start justify-between gap-3"><div><h2>{d.plan.name}</h2><p className="text-soft">{d.plan.description}</p></div>{p.paid ? <Badge tone={p.paid.last_day ? "warn" : "good"}>{p.paid.last_day ? "Stopped" : "Active"}</Badge> : d.subscription ? <Badge tone="info">Given by our team</Badge> : null}</div>
      <p className="mt-3 font-semibold">{p.paid ? `${rand(p.paid.next_minor)} a ${EVERY[p.paid.interval]}` : d.subscription ? "No payment needed" : d.plan.price_minor === null ? "Price agreed with you" : free ? "Free" : `${money(d.plan.price_minor / 100, d.plan.currency)} a month`}{p.paid?.founding_number && <> <Badge tone="gold">First member {p.paid.founding_number}</Badge></>}</p>
      {p.paid ? <p className="mt-1">{p.paid.last_day ? `Your plan works until ${day(p.paid.last_day)}. Nothing more is taken.` : p.paid.auto_renew ? `We take the next payment from your card on ${day(p.paid.next_on)}.` : `Paid by hand. You get the next invoice on ${day(p.paid.next_on)}.`}</p> : d.subscription && <p className="mt-1">Since {day(d.subscription.starts_at)}{d.subscription.ends_at && `, until ${day(d.subscription.ends_at)}`}</p>}
      {p.paid && edit && <Manage p={p} act={act} reload={l.reload} />}</section>
    {!!p.choices.length && (edit ? <Choose choices={p.choices} act={act} invoices={invoices} given={!!d.subscription} /> : <p className="mt-8 text-soft">An Owner, or someone who looks after your payments, can choose a paid plan.</p>)}
    <section className="mt-10"><h2>What {d.plan.name} includes</h2><div className="mt-3"><Facts items={d.limits.map((x: Row) => [x.label, used?.(x, d) ?? (x.value === 1 ? "Included" : x.value)])} /></div></section>
    <p className="mt-6 flex flex-wrap gap-5"><Link className="link" href={invoices}>See your invoices</Link><Link className="link" href="/pricing">Compare all plans</Link></p>
    {!p.selling && <div className="mt-8"><Note title="Paid plans are not on sale yet">Nobody is charged today. <Link className="link" href="/pricing">See the plans</Link> or <Link className="link" href="/contact?topic=partnership">ask for a pilot</Link>.</Note></div>}</>; }}</View></>;
}

function Manage({ p, act, reload }: { p: Row; act: string; reload: () => void }) {
  const { api } = useApp(), post = async (path: string, body: Row = {}) => { await api(`${act}/${path}`, { method: "POST", body }); reload(); }, x = p.paid;
  return <>{p.card && <p className="mt-4 border-t border-line pt-4">Your card: <strong className="capitalize">{p.card.brand}</strong> ending in <strong>{p.card.last4}</strong>{p.card.exp_month && `, valid until ${String(p.card.exp_month).padStart(2, "0")}/${p.card.exp_year}`}</p>}
    <div className="mt-4 flex flex-wrap gap-2">{x.last_day ? <Act className="btn btn-main" done="Your plan goes on." run={() => post("continue")}>Keep my plan</Act> : <>
      <Act done="Stopped." confirm={{ title: "Stop this plan?", text: p.open_invoice ? "This period is not paid yet, so the plan ends now and you owe nothing." : `It keeps working until the day before ${day(x.next_on)}, which you already paid for. After that you go on with the free plan, and nothing more is taken.`, yes: "Stop the plan" }} run={() => post("cancel")}>Stop the plan</Act>
      {p.card && <Act done="Your card is removed. You get an invoice before each new period." confirm={{ title: "Remove this card?", text: "Your plan goes on. For the next period you get an invoice and pay it yourself.", yes: "Remove it" }} run={async () => { await api(`${act}/card`, { method: "DELETE" }); reload(); }}>Remove the card</Act>}</>}
      {x.money_back_until && !p.open_invoice && <Act className="btn btn-bad" done="Done. Your money is on its way back." confirm={{ title: "Take your purchase back?", text: "The plan ends now, and all of the money goes back the way you paid. The bank can take up to 10 working days.", yes: "End it and pay me back" }} run={() => post("cancel", { money_back: true })}>Get my money back</Act>}</div>
    {x.money_back_until && <p className="mt-3 text-[.95rem] text-soft">You can change your mind until {day(x.money_back_until)} and get all of it back.</p>}</>;
}

function Choose({ choices, act, invoices, given }: { choices: Row[]; act: string; invoices: string; given: boolean }) {
  const { api } = useApp(), asked = useSearchParams().get("plan"), first = choices.find((c) => c.code === asked) ?? choices[0];
  const [code, setCode] = useState<string>(first.code), [interval, setInterval_] = useState("month"), [renew, setRenew] = useState("yes");
  const c = choices.find((x) => x.code === code)!, at = c.prices[interval] ? interval : Object.keys(c.prices)[0], cost = c.prices[at], yearly = c.prices.year, monthly = c.prices.month;
  const saved = yearly && monthly ? monthly.total_minor * 12 - yearly.total_minor : 0;
  return <section className="mt-10 max-w-3xl" aria-label="Choose a paid plan"><h2>Choose a paid plan</h2>{given && <p className="mt-1 text-soft">It takes the place of the plan our team gave you.</p>}
    {c.problem && !cost ? <div className="mt-4"><Note tone="warn" title={c.name}>{c.problem.message} {c.problem.code === "address_needed" ? <Link className="link" href={invoices}>Add your address</Link> : <Link className="link" href="/contact?topic=partnership">Ask us</Link>}</Note></div> : <div className="mt-4 space-y-6">
      {choices.length > 1 && <Input f={{ name: "plan", label: "Plan", kind: "choice", required: true, options: choices.map((x) => ({ value: x.code, label: x.name, text: x.description })) }} value={code} onChange={(v) => setCode(String(v))} />}
      <Input f={{ name: "interval", label: "How often do you want to pay?", kind: "choice", required: true, options: Object.entries(c.prices as Record<string, Row>).map(([k, v]) => ({ value: k, label: k === "year" ? "Once a year" : "Each month", text: rand(v.total_minor) + (k === "year" && saved > 0 ? `. You save ${rand(saved)}` : "") })) }} value={at} onChange={(v) => setInterval_(String(v))} />
      <Input f={{ name: "renew", label: "And the next time?", kind: "choice", required: true, options: [{ value: "yes", label: "Take it from my card", text: `The same amount each ${EVERY[at]}, until you stop it. Card only.` }, { value: "no", label: "I pay by hand", text: `By card, from your bank or with Capitec Pay. We send an invoice each ${EVERY[at]}.` }] }} value={renew} onChange={(v) => setRenew(String(v))} />
      <div className="rounded-[12px] bg-mist p-5"><h3>Check your order</h3><dl className="rows mt-2">{([["Plan", `${c.name}, one ${EVERY[at]}`], ...(cost.vat_minor ? [["VAT in this price", rand(cost.vat_minor)]] : []), ["You pay today", rand(cost.total_minor)], ["After that", renew === "yes" ? `${rand(cost.total_minor)} from your card each ${EVERY[at]}, until you stop` : "Nothing by itself. We send an invoice"]] as [string, string][]).map(([k, v]) => <div key={k} className="flex flex-wrap justify-between gap-x-6 py-2.5"><dt className="text-soft">{k}</dt><dd className="font-semibold tabular-nums">{v}</dd></div>)}</dl>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-[.95rem]"><li>Change your mind within seven days and you get all of it back.</li><li>Stop whenever you like, on this page.</li><li>{SAFE}</li></ul>
        <div className="mt-5"><Act className="btn btn-main" run={async () => goPay((await api(`${act}/checkout`, { method: "POST", body: { plan_code: code, interval: at, renew: renew === "yes", total_minor: cost.total_minor } })).url)}>Pay {rand(cost.total_minor)}</Act></div><p className="mt-3 text-[.95rem] text-soft">By paying you agree to our <Link className="link" href="/legal/terms">terms of use</Link>.</p></div></div>}</section>;
}

/** Where people come back to. The bank can need a moment, so it looks again by itself for a while. */
export function PlanDone({ plan, invoices }: { plan: string; invoices: string }) {
  const { api, reloadMe } = useApp(), ref = useSearchParams().get("reference"), [r, set] = useState<Row | null>(null), [problem, setProblem] = useState(""), [turn, setTurn] = useState(0), waiting = r?.status === "started" && !r.refused;
  useEffect(() => {
    if (!ref || (r && !waiting) || turn > 30) return;
    const x = setTimeout(async () => { try { const got = await api(`/payments/${encodeURIComponent(ref)}`); setProblem(""); set(got); if (got.settled) await reloadMe(); } catch (e) { setProblem(e instanceof ApiError ? e.message : "We could not check the payment."); } setTurn((n) => n + 1); }, turn ? Math.min(2000 + turn * 500, 10_000) : 0);
    return () => clearTimeout(x);
  }, [api, ref, r, turn, waiting, reloadMe]);
  if (!ref) return <><Head title="Payment" /><Empty title="No payment to show"><Link className="link" href={plan}>Go to your plan</Link></Empty></>;
  if (!r) return <><Head title="Payment" />{problem && turn > 1 ? <Note tone="bad" title={problem}><p>If you paid, your money is safe. We check every payment ourselves, and you get an email.</p><Link className="link" href={plan}>Go to your plan</Link></Note> : <Loading rows={2} />}</>;
  const total = rand(r.amount_minor), again = <div className="mt-5 flex flex-wrap gap-2"><Link className="btn btn-main" href={r.invoice_id && r.purpose === "invoice" ? `${invoices}/${r.invoice_id}` : plan}>Try again</Link><Link className="btn btn-line" href="/support">Ask for help</Link></div>;
  return <div aria-live="polite" className="max-w-2xl">{r.test && <div className="mb-6"><TestNote /></div>}{r.settled ? <><Head title="Thank you, it is paid" intro={r.plan ? `Your ${r.plan} plan works from now on. We received ${total}.` : `We received ${total}.`} /><p>The invoice is in your email{r.invoice_id ? " and here." : ", as soon as our team has checked it."}</p><div className="mt-5 flex flex-wrap gap-2"><Link className="btn btn-main" href={plan}>See your plan</Link>{r.invoice_id && <Link className="btn btn-line" href={`${invoices}/${r.invoice_id}`}>Open the invoice</Link>}</div></>
    : r.status === "paid" ? <><Head title="We received your money" /><Note tone="warn" title="Our team is looking at it"><p>{total} arrived, but something did not match, for example because you had paid already. We will finish it or pay it back. You don’t need to do anything.</p></Note><p className="mt-5"><Link className="link" href="/support">Ask our support team</Link></p></>
    : r.status === "failed" ? <><Head title="The payment did not go through" intro="Nothing was taken." />{r.failure && <p>The bank says: {r.failure}</p>}{again}</>
    : r.status === "abandoned" || r.refused ? <><Head title="You did not finish paying" intro="Nothing was taken." />{again}</>
    : <><Head title="Waiting for your bank" intro="This can take a few minutes. You can close this page, and we will email you." /><Loading rows={1} />{turn > 30 && <button type="button" className="btn btn-line mt-4" onClick={() => setTurn(1)}>Look again</button>}</>}</div>;
}

/** Paying one invoice, by card or from the bank. */
export function PayInvoice({ v, id }: { v: Row; id: string }) {
  const { api } = useApp(), [keep, setKeep] = useState(false);
  if (!v.pay_online) return null;
  return <section className="mb-6 max-w-3xl rounded-[12px] bg-mist p-5" aria-label="Pay this invoice online"><h2>Pay online</h2><p className="mt-1">{SAFE}</p>{v.test && <div className="mt-3"><TestNote /></div>}
    {v.for_plan && <div className="mt-3"><Input f={{ name: "keep", label: "Keep my card and take the next payments from it, until I stop it", kind: "check", help: "This works for cards only, so the payment page then leaves out the banks." }} value={keep} onChange={(x) => setKeep(!!x)} /></div>}
    <div className="mt-4"><Act className="btn btn-main" run={async () => goPay((await api(`/invoices/${id}/pay`, { method: "POST", body: { keep_card: keep } })).url)}>{keep ? "Pay by card" : "Pay by card or from your bank"}</Act></div></section>;
}

/** On the public page with prices: straight to the right plan page, whoever is looking. */
export function ChoosePlan({ code, name, who }: { code: string; name: string; who: string }) {
  const { me } = useApp(), mine = (me?.organisations ?? []).filter((o: Row) => !!o.international === (who === "international"));
  return <Link className="btn btn-main w-full" href={who === "person" ? `/account/plan?plan=${code}` : mine.length === 1 ? `/orgs/${mine[0].id}/plan?plan=${code}` : me && !mine.length ? "/orgs/new" : "/orgs"}>Choose {name}</Link>;
}
