import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import type { PageOf } from "@afrivexis/shared";
import { LessonRow } from "@afrivexis/ui/lists";
import { Empty, PageHead } from "@afrivexis/ui/ui";
import { maybe, meta, NONE } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Lessons", description: "Short, plain lessons on money, business, bidding and skills.", alternates: { canonical: "/learn" } };
const TOPIC: Record<string, string> = { living: "Everyday money and skills", start: "Finding and testing an idea", compliance: "Registering and papers", money: "Business money", invest: "Saving and investing", growth: "Growing", tenders: "Tenders", mining: "Mining and minerals" };
export default async function Learn() {
  const [l, m] = await Promise.all([maybe<PageOf>("/content?kind=lesson&size=50", NONE), meta()]);
  const topics = [...new Set(l.items.map((x) => x.topic ?? "other"))].sort((a, b) => Object.keys(TOPIC).indexOf(a) - Object.keys(TOPIC).indexOf(b));
  return <div className="wrap py-8"><PageHead title="Lessons" intro="Free, short and written in plain words."><Link className="btn btn-main" href="/money">Money skills</Link>{m.features.stories && <Link className="btn btn-line" href="/news?kind=tutorial">Tutorials by merchants</Link>}{m.features.campaigns && <Link className="btn btn-line" href="/campaigns">Campaigns by banks and partners</Link>}{m.features.research && <Link className="btn btn-line" href="/guides">Guides and reports</Link>}</PageHead>
    {topics.length ? <div className="grid gap-x-10 gap-y-8 lg:grid-cols-2">{topics.map((t) => <section key={t}><h2>{TOPIC[t] ?? "More"}</h2><ul className="mt-2 -ml-3">{l.items.filter((x) => (x.topic ?? "other") === t).map((x) => <LessonRow key={x.id} l={x} />)}</ul></section>)}</div> : <Empty title="Lessons are on their way" />}</div>;
}
