import type { Metadata } from "next";
import { site } from "@afrivexis/ui/lib/server";
import Link from "@afrivexis/ui/link";
import { Facts, Note, PageHead } from "@afrivexis/ui/ui";
import { Cards } from "@/components/cards";

export const metadata: Metadata = { title: "Investor relations", description: "Company information about Afrivexis for investors, and how to reach us.", alternates: { canonical: "/investors" } };

export default async function Investors() {
  const { fields: f } = await site();
  const company: [string, string][] = [["Legal name", f["company.legal_name"]], ["Registration number", f["company.registration_number"]], ["Directors", f["company.directors"]], ["Address", f["company.address"]]];
  return <div className="wrap max-w-5xl py-8">
    <PageHead title="Investor relations" intro={f["corporate.investors_intro"]}><Link className="btn btn-main" href="/contact?topic=partnership">Write to us</Link></PageHead>
    <Note title="This is not an offer">Nothing on this page offers shares or advises you to invest. We never ask for money by message.</Note>
    <section className="mt-10"><h2>What to know about us</h2><Cards items={f["corporate.investors"]} /></section>
    <section className="mt-12"><h2 className="mb-4">Company details</h2>{f["company.legal_name"] ? <Facts items={company} /> : <p className="text-soft">{f["company.pending_note"]}</p>}</section>
    <p className="mt-10">Do you want to invest in businesses on Afrivexis? <Link className="link" href="/investment">See the investor directory</Link>.</p>
  </div>;
}
