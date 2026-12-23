import type { Metadata } from "next";
import { STATUS, type Row } from "@afrivexis/shared";
import { Note, PageHead, Status } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "How we check", description: "What each verification level and listing label means, and what it does not promise.", alternates: { canonical: "/verification" } };
export default async function Verification() {
  const v = await need("/verification/levels");
  return <div className="wrap max-w-4xl py-8"><PageHead title="How we check" intro="Nobody can buy a badge. A person records what they checked, how, and when it expires." /><section><h2>Levels for companies</h2><ol className="rows mt-2">{v.levels.map((l: Row) => <li key={l.level} className="py-3.5"><strong className="block">Level {l.level}: {l.name}</strong>{l.means}</li>)}</ol></section><section className="mt-8"><h2>Sellers outside Africa</h2><p className="mt-2 max-w-2xl">They are shown only after we confirm the company register entry, the address and who is in charge, and look at the sanctions lists. We repeat this every year. We also look at each product before it is public. We do not test products or visit factories.</p></section><div className="my-8"><Note tone="warn">{v.disclaimer}</Note></div><section><h2>Labels on listings</h2><dl className="rows mt-2">{["verified_active", "unverified_lead", "upcoming", "closed", "cancelled", "suspended"].map((s) => <div key={s} className="flex flex-wrap gap-x-4 gap-y-1 py-3"><dt className="w-40"><Status value={s} /></dt><dd className="flex-1 basis-64">{STATUS[s].means}</dd></div>)}</dl></section></div>;
}
