import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { opts, query, STORY, TOPIC, type PageOf } from "@afrivexis/shared";
import { StoryCard } from "@afrivexis/ui/story";
import { Empty, PageHead, Pager } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Tutorials and news", description: "Business tutorials, news and updates from merchants on Afrivexis. A person checks each one first.", alternates: { canonical: "/news" } };
const KINDS = [{ value: "", label: "Everything" }, { value: "tutorial", label: "Tutorials" }, { value: "news", label: "News" }, { value: "update", label: "Business updates" }];
export default async function News({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const p = await searchParams, kind = p.kind && p.kind in STORY ? p.kind : undefined, topic = p.topic && p.topic in TOPIC ? p.topic : undefined, l = await need<PageOf>(`/stories${query({ kind, topic, page: p.page, size: 18 })}`);
  const row = (list: { value: string; label: string }[], now: string | undefined, to: (v: string) => string, label: string) => <nav aria-label={label}><ul className="mb-4 flex flex-wrap gap-2">{list.map((t) => <li key={t.value}><Link aria-current={(now ?? "") === t.value ? "page" : undefined} className="btn btn-line btn-small aria-[current=page]:bg-navy aria-[current=page]:text-white" href={to(t.value)}>{t.label}</Link></li>)}</ul></nav>;
  return <div className="wrap py-8"><PageHead title="Tutorials and news" intro="Written and filmed by merchants. We look at each one first, and anything that sells something says so."><Link className="btn btn-line" href="/learn">Our own lessons</Link></PageHead>
    {row(KINDS, kind, (v) => `/news${query({ kind: v, topic })}`, "Kind")}{row([{ value: "", label: "All topics" }, ...opts(TOPIC)], topic, (v) => `/news${query({ kind, topic: v })}`, "Topic")}
    {l.items.length ? <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{l.items.map((s) => <StoryCard key={s.id} s={s} />)}</ul> : <Empty title="Nothing here yet"><p>Do you have something to teach or tell? <Link className="link" href="/portal/post">Post it from the merchant portal</Link></p></Empty>}
    <Pager page={l.page} size={l.size} total={l.total} href={(x) => `/news${query({ kind, topic, page: x })}`} /></div>;
}
