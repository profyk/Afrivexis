"use client";
import Link from "./link";
import { useState } from "react";
import { ApiError, day, INVOICE_STATUS, money, type Field, type PageOf, type Row } from "@afrivexis/shared";
import { FormButton, Head } from "./area";
import { Act, useApp, useLoad, View } from "./client";
import { API } from "./lib/env";
import { supabase } from "./lib/supabase";
import { PayInvoice } from "./plan";
import { Badge, Empty, Facts } from "./ui";

export function InvoiceBadge({ i }: { i: Row }) { const s = INVOICE_STATUS[i.kind === "credit_note" ? "credit_note" : i.status]; return <Badge tone={s.tone}>{s.label}</Badge>; }

/** Saves a PDF or a spreadsheet file. It needs a sign-in, so a plain link can't open it. */
export async function saveFile(path: string) {
  const token = (await supabase().auth.getSession()).data.session?.access_token;
  const r = await fetch(`${API}/api/v1${path}`, { headers: { authorization: `Bearer ${token}` } }).catch(() => null);
  if (!r?.ok) throw new ApiError(r?.status ?? 0, "pdf", "The file could not be made. Please try again.");
  const url = URL.createObjectURL(await r.blob()), a = document.createElement("a");
  a.href = url; a.download = /filename="([^"]+)"/.exec(r.headers.get("content-disposition") ?? "")?.[1] ?? "Afrivexis-invoice.pdf"; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
/** `of` is client-invoices for an invoice from one merchant to another client. */
export const PdfButton = ({ id, className = "btn btn-main", of = "invoices" }: { id: string; className?: string; of?: string }) => <Act className={className} run={() => saveFile(`/${of}/${id}/pdf`)}>Download PDF</Act>;

const STAMP: Record<string, string> = { Draft: "text-warn", Paid: "text-good", Cancelled: "text-bad" };
/** The invoice as it looks on paper. It shows the same words and amounts as the PDF. */
export function InvoicePaper({ v }: { v: Row }) {
  const who = (label: string, x: Row) => <div><p className="text-[.925rem] text-soft">{label}</p><p className="font-semibold">{x.name}</p>{x.lines.map((l: string) => <p key={l} className="whitespace-pre-line text-[.95rem]">{l}</p>)}</div>;
  const sum = ([k, a]: [string, string]) => <div key={k} className="flex justify-between gap-4 px-4 py-1"><dt className="text-soft">{k}</dt><dd className="tabular-nums">{a}</dd></div>;
  return <article aria-label={`${v.title} ${v.number ?? "draft"}`} className="max-w-3xl overflow-hidden rounded-[14px] border border-line bg-surface">
    {v.brand.ours ? <><div className="flex items-center gap-3 bg-navy px-5 py-4 text-white sm:px-8"><img src="/brand/email-mark.png" alt="" width={48} height={48} /><div><p className="font-head text-[1.25rem] font-semibold leading-tight">Afrivexis</p><p className="text-[.925rem]">Connecting Africa to Opportunity</p></div></div><div className="weave" /></> : <div className="border-b-4 border-gold bg-navy px-5 py-5 text-white sm:px-8"><p className="font-head break-words text-[1.35rem] font-semibold leading-tight">{v.brand.name}</p></div>}
    <div className="space-y-7 px-5 py-6 sm:px-8">
      <div className="flex flex-wrap items-start justify-between gap-5"><div><h2 className="!text-[1.6rem]">{v.title}</h2>{v.stamp && <p className={`mt-2 inline-block rounded-[6px] border-2 border-current px-3 py-0.5 font-semibold ${STAMP[v.stamp]}`}>{v.stamp}</p>}</div><dl className="grid grid-cols-[auto_auto] gap-x-5 gap-y-0.5 text-[.95rem]">{v.facts.map(([k, x]: [string, string]) => <div key={k} className="contents"><dt className="text-soft">{k}</dt><dd className="font-semibold">{x}</dd></div>)}</dl></div>
      <div className="grid gap-6 sm:grid-cols-2">{who("From", v.seller)}{who("To", v.buyer)}</div>
      <div><div className="relative overflow-x-auto" tabIndex={0}><table className="table"><thead><tr><th scope="col">What it is for</th><th scope="col" className="!text-right max-sm:hidden">How many</th><th scope="col" className="!text-right max-sm:hidden">Price</th><th scope="col" className="!text-right">Amount</th></tr></thead><tbody>{v.lines.map((l: Row, i: number) => <tr key={i}><td className="whitespace-pre-line break-words">{l.description}<span className="block text-soft sm:hidden">{l.quantity} × {l.unit}</span></td><td className="text-right tabular-nums max-sm:hidden">{l.quantity}</td><td className="whitespace-nowrap text-right tabular-nums max-sm:hidden">{l.unit}</td><td className="whitespace-nowrap text-right tabular-nums">{l.amount}</td></tr>)}</tbody></table></div>
        <div className="mt-3 flex flex-wrap justify-between gap-4"><p className="text-[.925rem] text-soft">{v.amounts_note}</p><dl className="w-full sm:w-80">{v.totals.map(sum)}<div className="mt-1 flex justify-between gap-4 rounded-[6px] border-l-4 border-gold bg-navy px-4 py-2.5 font-semibold text-white"><dt>{v.total[0]}</dt><dd className="tabular-nums">{v.total[1]}</dd></div>{!!v.after.length && <div className="mt-1">{v.after.map(sum)}</div>}</dl></div></div>
      {v.pay && <section><h3>How to pay</h3><p className="mt-1 text-soft">{v.pay_note}</p><dl className="mt-2 grid max-w-md grid-cols-[auto_1fr] gap-x-5 gap-y-0.5">{v.pay.map(([k, x]: [string, string]) => <div key={k} className="contents"><dt className="text-soft">{k}</dt><dd className="whitespace-pre-line break-words font-semibold">{x}</dd></div>)}</dl><p className="mt-3 text-[.925rem] text-soft">{v.brand.ours ? "Stay safe: if an email says our bank details have changed, do not pay. Compare them with this page first." : v.safe_note}</p></section>}
      {v.notes.map((n: string) => <p key={n} className="whitespace-pre-line">{n}</p>)}</div></article>;
}

const details: Field[] = [{ name: "name", label: "Name on the invoice", required: true, max: 200 }, { name: "address", label: "Address", kind: "long", required: true, max: 400 }, { name: "vat_number", label: "VAT number", help: "Only if you are registered for VAT." }, { name: "email", label: "Email for invoices", kind: "email", help: "Leave empty to send them to the people who look after your plan." }, { name: "reference", label: "Your own reference", max: 60, help: "For example a purchase order number. It stands on each new invoice." }];
/** `api` is /me or /organisations/…, and `at` is the address of this page. */
export function InvoiceList({ api: base, at, edit = true }: { api: string; at: string; edit?: boolean }) {
  const { api } = useApp(), [page, setPage] = useState(1), l = useLoad<PageOf & { details: Row | null }>(`${base}/invoices?page=${page}`);
  return <><Head title="Invoices from Afrivexis" intro="Every invoice and credit note for your plan or our services, ready to download for your records." /><View from={l}>{(d) => <>{d.items.length ? <><ul className="rows">{d.items.map((i) => <li key={i.id} className="flex flex-wrap items-center justify-between gap-3 py-4"><div className="min-w-0 flex-1 basis-60"><p className="flex flex-wrap items-center gap-2"><Link className="font-semibold hover:underline" href={`${at}/${i.id}`}>{i.number}</Link><InvoiceBadge i={i} /></p><p>{i.what}</p><p className="text-soft">{day(i.issued_on)}{i.kind === "invoice" && (i.paid_on ? `, paid ${day(i.paid_on)}` : ["issued", "overdue"].includes(i.status) ? `, pay by ${day(i.due_on)}` : "")}</p></div><p className="font-semibold tabular-nums">{i.kind === "credit_note" && "−"}{money(i.total_minor / 100, i.currency)}</p><PdfButton id={i.id} className="btn btn-line btn-small" /></li>)}</ul><div className="mt-5 flex gap-2">{page > 1 && <button type="button" className="btn btn-line btn-small" onClick={() => setPage(page - 1)}>Newer</button>}{page * d.size < d.total && <button type="button" className="btn btn-line btn-small" onClick={() => setPage(page + 1)}>Older</button>}</div></> : <Empty title="No invoices yet"><p>When you pay for a plan or a service, the invoice is here and in your email.</p></Empty>}
    <section className="mt-10"><div className="flex flex-wrap items-center justify-between gap-3"><h2>Details on your invoices</h2>{edit && <FormButton label={d.details ? "Change" : "Add your details"} title="Details on your invoices" fields={details} start={d.details ?? {}} done="Saved. Your next invoice uses it." send={async (v) => { await api(`${base}/invoice-details`, { method: "PUT", body: v }); l.reload(); }} />}</div><div className="mt-3">{d.details ? <Facts items={[["Name", d.details.name], ["Address", d.details.address], ["VAT number", d.details.vat_number], ["Email for invoices", d.details.email], ["Your own reference", d.details.reference]].filter(([, x]) => x) as [string, string][]} /> : <p className="text-soft">Until you add them, we use your name only. Add your address and VAT number if your bookkeeper needs them.</p>}</div></section></>}</View></>;
}
export function InvoicePage({ id, back }: { id: string; back: string }) {
  const l = useLoad(`/invoices/${id}`);
  return <View from={l}>{(v) => <><Head title={`${v.title} ${v.number}`}><Link className="btn btn-line" href={back}>All invoices</Link><PdfButton id={id} /></Head><PayInvoice v={v} id={id} /><InvoicePaper v={v} />{!!v.credit_notes.length && <section className="mt-8"><h2>Credit notes</h2><ul className="rows mt-2 max-w-3xl">{v.credit_notes.map((c: Row) => <li key={c.id} className="flex flex-wrap justify-between gap-3 py-3"><Link className="link" href={`${back}/${c.id}`}>{c.number}</Link><span>{c.reason}</span><span className="font-semibold tabular-nums">{c.total}</span></li>)}</ul></section>}{v.credits && <p className="mt-6"><Link className="link" href={`${back}/${v.credits}`}>See the invoice it belongs to</Link></p>}<p className="mt-6 text-soft">Something wrong? <Link className="link" href="/support">Ask our support team</Link></p></>}</View>;
}
