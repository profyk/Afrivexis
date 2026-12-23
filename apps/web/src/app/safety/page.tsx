import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import type { Row } from "@afrivexis/shared";
import { Note, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Stay safe from scams", description: "Signs of a fake tender, job or grant, and what to do.", alternates: { canonical: "/safety" } };
export default async function Safety() {
  const s = await need("/safety/advice");
  return <div className="wrap max-w-4xl py-8"><PageHead title="Stay safe from scams" intro="Fake tenders, jobs and grants are common. These signs help you spot them." /><Note tone="warn" title="Real tenders, jobs and grants do not ask you to pay to win" /><section className="mt-8"><h2>Warning signs</h2><ul className="rows mt-2">{s.signs.map((x: Row) => <li key={x.code} className="py-3">{x.advice}</li>)}</ul></section><section className="mt-8"><h2>If you think it is a scam</h2><ol className="prose mt-2 list-decimal pl-5">{s.steps.map((x: string) => <li key={x}>{x}</li>)}</ol></section><p className="mt-8 flex flex-wrap gap-5"><Link className="btn btn-main" href="/contact?topic=report">Tell us about a scam</Link><Link className="btn btn-line" href="/help/stay-safe">Read more</Link></p></div>;
}
