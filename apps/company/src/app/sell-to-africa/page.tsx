import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { money, type Row } from "@afrivexis/shared";
import Link from "@afrivexis/ui/link";
import { meta, need } from "@afrivexis/ui/lib/server";
import { Note, PageHead } from "@afrivexis/ui/ui";
export const metadata: Metadata = { title: "Sell to Africa", description: "Show your machinery and products to wholesalers and businesses in Africa. We check every company first.", alternates: { canonical: "/sell-to-africa" } };
const STEPS = [["Open an account", "For a registered company outside Africa. You give your registration number and official website."], ["We check your company", "A person confirms your registration, your address and who is in charge, and looks at the sanctions lists. The check is free, and we repeat it every year."], ["Start your plan", "You need one to be shown. Paying never changes the result of a check or your place in a search."], ["Add your products", "Say what the price covers, which countries you deliver to, and who repairs it in Africa. A person looks at each product first."], ["Answer buyers", "Buyers write to you, or ask for a quotation. You agree on terms and payment directly. Afrivexis takes no commission."]];
export default async function Sell() {
  const [d, m] = await Promise.all([need<Row>("/meta/pricing"), meta()]), plan = d.plans.find((p: Row) => p.audience === "international");
  if (!m.features.international_sellers) notFound();
  return <div className="wrap max-w-5xl py-8"><PageHead title="Show your products to buyers in Africa" intro="For manufacturers and exporters in other parts of the world. African wholesalers and businesses come here to find what they cannot buy nearby."><Link className="btn btn-main" href="/orgs/new?from=abroad">Open an account</Link></PageHead>
    <Note title="African suppliers come first">In every search, suppliers in Africa are listed before you, and your pages say that you sell from abroad. It is how we help African businesses grow.</Note>
    <section className="mt-10"><h2>How it works</h2><ol className="rows mt-3">{STEPS.map(([h, t], i) => <li key={h} className="flex gap-4 py-4"><span aria-hidden className="font-head flex size-9 shrink-0 items-center justify-center rounded-full bg-navy font-semibold text-white">{i + 1}</span><p><strong className="block">{h}</strong>{t}</p></li>)}</ol></section>
    {plan && <section className="mt-10"><h2>What it costs</h2><p className="mt-2 max-w-2xl">{plan.price_minor == null ? "We agree on a price with you." : <><strong>{money(plan.price_minor / 100, plan.currency)} a month</strong>{plan.indicative && ", as a guide. The final price may change."}</>}{!m.features.billing && " Plans are not on sale yet, so nobody is charged today."} <Link className="link" href="/pricing">See what is included</Link></p></section>}
    <section className="mt-10"><h2>What you cannot sell here</h2><p className="mt-2 max-w-2xl">Weapons, drugs, copies of a brand, hazardous waste, wildlife and goods under sanctions. Used machines must say so, because many countries limit them.</p></section>
    <p className="mt-8">Is your company in Africa? <Link className="link" href="/portal">Open a merchant account</Link> instead. It is free.</p></div>;
}
