import type { Metadata } from "next";
import Link from "next/link";
import { count, day, money, query, type Row } from "@afrivexis/shared";
import { PageHead } from "@/components/ui";
import { need } from "@/lib/server";
export const metadata: Metadata = { title: "Our results", description: "Contracts, sales, funding and jobs that members say Afrivexis helped with, and how many we confirmed.", alternates: { canonical: "/results" } };
export default async function Results({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const p = await searchParams, r = await need(`/results/summary${query({ period_start: p.from, period_end: p.to })}`);
  const cell = (x: Row) => x.small ? "Fewer than 5 members" : <>{count(x.results ?? 0)}{!!x.people && `, ${count(x.people)} people`}{x.money.map((m: Row) => <span key={m.currency} className="block text-soft">{money(m.total, m.currency)}</span>)}</>;
  return <div className="wrap max-w-4xl py-8"><PageHead title="Our results" intro={r.note} /><form className="mb-6 flex flex-wrap items-end gap-3"><label>From<input type="date" name="from" className="field" defaultValue={r.period_start} /></label><label>To<input type="date" name="to" className="field" defaultValue={r.period_end} /></label><button className="btn btn-line">Show</button></form>
    <div className="overflow-x-auto"><table className="table"><caption className="pb-2 text-left text-soft">{day(r.period_start)} to {day(r.period_end)}</caption><thead><tr><th scope="col">Result</th><th scope="col">Confirmed</th><th scope="col">Reported</th></tr></thead><tbody>{r.results.map((x: Row) => <tr key={x.kind}><th scope="row" className="!text-ink">{x.name}</th><td className="tabular-nums">{cell(x.confirmed)}</td><td className="tabular-nums">{cell(x.reported)}</td></tr>)}</tbody></table></div>
    <p className="mt-6"><Link className="link" href="/account/results">Add your own result</Link></p></div>;
}
