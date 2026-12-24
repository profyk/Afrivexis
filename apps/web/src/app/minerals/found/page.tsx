import type { Metadata } from "next";
import type { Row } from "@afrivexis/shared";
import { FarmRule } from "@afrivexis/ui/farming";
import { guide } from "@afrivexis/ui/lib/minerals";
import Link from "@afrivexis/ui/link";
import { land } from "@afrivexis/ui/minerals";
import { Empty, Note, PageHead } from "@afrivexis/ui/ui";

export const metadata: Metadata = { title: "I found something", description: "What to do when you find a mineral, a gemstone, a fossil or a strange stone in Africa: stay safe, stay legal and keep your name on it.", alternates: { canonical: "/minerals/found" } };
const STEPS = [
  ["Leave it where it is", "Do not dig, break or sell anything. In most countries the State holds the minerals, and digging without a licence is a crime. The place where a stone lies is also worth more to an expert than the stone in your hand."],
  ["Think of your safety first", "Never go into an old shaft or a hole. Do not touch grey or blue fibres that look like wool, or bright yellow and green crusts. They can be asbestos or uranium. Wash your hands."],
  ["Take photos", "One from far with the hills or a road, and one close with a coin or a pen beside it. Write down the day, and who was with you."],
  ["Keep the exact place to yourself", "Do not post it online. People may come and dig, and somebody can get hurt."],
  ["Write it down with a date", "Tell Afrivexis privately. You get a reference and a dated proof that these were your words on that day. We do not need the exact place."],
  ["Tell the right office", "The mining department, a university geology department or a museum can say what it is. The rules for your country are below."],
];
const Group = ({ rules }: { rules: Row[] }) => <>{[...new Set(rules.map((r) => r.country_code))].map((c) => <details key={c ?? "all"} className="border-b border-line py-2" open={c === "ZA" || undefined}><summary className="font-head py-2 text-[1.1rem] font-semibold">{c ? land(c) : "Everywhere"}</summary><ul className="rows">{rules.filter((r) => r.country_code === c).map((r) => <FarmRule key={r.code} r={r} />)}</ul></details>)}</>;
export default async function FoundIt() {
  const { rules } = await guide(), find = rules.filter((r) => r.topic === "minerals_find"), start = rules.filter((r) => r.topic === "minerals_start");
  return <div className="wrap py-8"><PageHead back={{ href: "/minerals", label: "Africa’s minerals" }} title="I found something" intro="Six steps that keep you safe, keep you legal and keep your name on what you found."><Link className="btn btn-main" href="/credit">Date my find</Link></PageHead>
    <ol className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{STEPS.map(([t, x], i) => <li key={t} className="card flex gap-4"><span aria-hidden="true" className="font-head flex size-11 shrink-0 items-center justify-center rounded-full bg-gold text-[1.1rem] font-semibold text-on-gold">{i + 1}</span><div><h2 className="!text-[1.1rem]">{t}</h2><p className="mt-1 text-soft">{x}</p></div></li>)}</ol>
    <div className="mt-8 max-w-[52rem]"><Note tone="warn" title="What finding it gives you">It gives you a true story with your name in it. By itself it does not give you the mineral, and no honest person can promise you money for it. In some countries, such as Kenya, a finder who reports may ask for the right first.</Note></div>
    <section className="mt-10 max-w-[52rem]"><h2>What the law says when you find something</h2><div className="mt-2">{find.length ? <Group rules={find} /> : <Empty title="We are reading these rules again" />}</div></section>
    <section id="start" className="mt-10 max-w-[52rem] scroll-mt-24"><h2>How to start legally</h2><p className="mt-1 text-soft">First read <Link className="link" href="/learn/start-a-mining-company">how to start a legal mining company</Link>.</p><div className="mt-2">{start.length ? <Group rules={start} /> : <Empty title="We are reading these rules again" />}</div></section>
    <div className="mt-8 max-w-[52rem]"><Note title="Information, not legal advice">Laws change. Ask the mining department of your country before you act. <Link className="link" href="/learn/illegal-mining">Read why illegal mining is never worth it</Link>.</Note></div></div>;
}
