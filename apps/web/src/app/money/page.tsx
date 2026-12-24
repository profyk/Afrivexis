import type { Metadata } from "next";
import type { PageOf } from "@afrivexis/shared";
import { Tile } from "@afrivexis/ui/icon";
import { LessonRow } from "@afrivexis/ui/lists";
import Link from "@afrivexis/ui/link";
import { meta, need } from "@afrivexis/ui/lib/server";
import { Sums } from "@afrivexis/ui/sums";
import { Note, Out, PageHead } from "@afrivexis/ui/ui";

export const metadata: Metadata = { title: "Money skills", description: "Free lessons on managing money, pricing, borrowing, saving and how investing works, with a calculator for your own numbers.", alternates: { canonical: "/money" } };
const PARTS = [["living", "Manage what you have", "Spending, saving, debt and papers.", "cash-outline", "green"], ["money", "Run the money of a business", "Prices, cash, loans, records and profit.", "storefront-outline", "gold"], ["invest", "Save and invest with open eyes", "What the words mean, what can go wrong and how to spot a scam.", "trending-up-outline", "blue"]] as const;
export default async function Money() {
  const [l, m] = await Promise.all([need<PageOf>("/content?kind=lesson&size=100"), meta()]);
  return <div className="wrap py-8"><PageHead title="Money skills" intro="Learn to manage money, run it in a business and understand investing. Free, short and in plain words."><Link className="btn btn-line" href="/learn">All lessons</Link>{m.features.campaigns && <Link className="btn btn-line" href="/campaigns">Campaigns by banks and partners</Link>}</PageHead>
    <div className="grid gap-6 lg:grid-cols-3">{PARTS.map(([topic, title, text, icon, look]) => { const items = l.items.filter((x) => x.topic === topic); return !!items.length && <section key={topic} className="card"><Tile big icon={icon} look={look} /><h2 className="mt-4">{title}</h2><p className="mt-1 text-soft">{text}</p><ul className="mt-3 -ml-3">{items.map((x) => <LessonRow key={x.id} l={x} />)}</ul></section>; })}</div>
    <div className="mt-10"><Sums /></div>
    <div className="mt-10 grid gap-5 md:grid-cols-2"><Note title="We teach. We never tell you what to buy.">These lessons explain how money works. For advice about your own case, speak to a licensed adviser. In South Africa you can check a name with the <Out href="https://www.fsca.co.za/Fais/Search_FSP.html">Financial Sector Conduct Authority</Out>.</Note>{m.features.gaps && <div className="rounded-[10px] bg-sun px-4 py-3"><p className="font-semibold">Ready to make something?</p><p className="mt-1">See what we buy from far away and could make here. <Link className="link" href="/gaps">Gaps to fill</Link></p></div>}</div></div>;
}
