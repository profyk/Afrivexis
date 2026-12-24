import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { LESSON_TOPIC, type PageOf } from "@afrivexis/shared";
import { LessonRow } from "@afrivexis/ui/lists";
import { Empty, PageHead } from "@afrivexis/ui/ui";
import { maybe, meta, NONE } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Lessons", description: "Short, plain lessons on your future, work, business, money and bidding.", alternates: { canonical: "/learn" } };
const ORDER = Object.keys(LESSON_TOPIC);
export default async function Learn() {
  const [l, m] = await Promise.all([maybe<PageOf>("/content?kind=lesson&size=100", NONE), meta()]);
  const topics = [...new Set(l.items.map((x) => x.topic ?? "other"))].sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));
  return <div className="wrap py-8"><PageHead title="Lessons" intro="Free, short and written in plain words."><Link className="btn btn-main" href="/future">Shape your future</Link><Link className="btn btn-line" href="/money">Money skills</Link>{m.features.stories && <Link className="btn btn-line" href="/news?kind=tutorial">Tutorials by merchants</Link>}{m.features.campaigns && <Link className="btn btn-line" href="/campaigns">Campaigns by banks and partners</Link>}{m.features.research && <Link className="btn btn-line" href="/guides">Guides and reports</Link>}</PageHead>
    {topics.length ? <div className="grid gap-x-10 gap-y-8 lg:grid-cols-2">{topics.map((t) => <section key={t}><h2>{LESSON_TOPIC[t] ?? "More"}</h2><ul className="mt-2 -ml-3">{l.items.filter((x) => (x.topic ?? "other") === t).map((x) => <LessonRow key={x.id} l={x} />)}</ul></section>)}</div> : <Empty title="Lessons are on their way" />}</div>;
}
