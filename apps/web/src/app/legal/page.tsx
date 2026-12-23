import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { day, type Row } from "@afrivexis/shared";
import { Badge, Facts, PageHead } from "@afrivexis/ui/ui";
import { site } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Legal information", alternates: { canonical: "/legal" } };
export default async function Legal() {
  const { fields: f, legal } = await site();
  return <div className="wrap max-w-4xl py-8"><PageHead title="Legal information" /><ul className="rows">{legal.map((d: Row) => <li key={d.slug} className="flex flex-wrap items-center justify-between gap-3 py-3.5"><Link className="link font-semibold" href={`/legal/${d.slug}`}>{d.title}</Link><span className="flex items-center gap-2 text-soft">Version {d.version}{d.effective_on && `, from ${day(d.effective_on)}`}{d.needs_legal_review && <Badge tone="warn">Draft</Badge>}</span></li>)}</ul>
    <section className="mt-10"><h2 className="mb-3">Who runs Afrivexis</h2>{f["company.legal_name"] ? <Facts items={[["Company", f["company.legal_name"]], ["Registration number", f["company.registration_number"]], ["Directors", f["company.directors"]], ["Address", f["company.address"]], ["Information officer", f["contact.information_officer"]]]} /> : <p>{f["company.pending_note"]}</p>}</section>
    <p className="mt-6">Send privacy and information requests through the <Link className="link" href="/contact?topic=privacy">contact page</Link>.</p></div>;
}
