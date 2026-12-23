import type { Metadata } from "next";
import Link from "@/components/link";
import { moment, query, words, type PageOf } from "@afrivexis/shared";
import { Badge, Empty, PageHead, Pager } from "@/components/ui";
import { need } from "@/lib/server";
export const metadata: Metadata = { title: "Events", description: "Webinars, workshops and trade events.", alternates: { canonical: "/events" } };
export default async function Events({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const p = await searchParams, l = await need<PageOf>(`/events${query({ past: p.past, page: p.page })}`);
  return <div className="wrap max-w-4xl py-8"><PageHead title={p.past ? "Past events" : "Events"}><Link className="btn btn-line" href={p.past ? "/events" : "/events?past=true"}>{p.past ? "Coming events" : "Past events"}</Link></PageHead>{l.items.length ? <ul className="rows">{l.items.map((e) => <li key={e.id} className="py-4"><p className="font-semibold text-bronze">{moment(e.starts_at, e.timezone)}</p><h2 className="mt-1 text-[1.15rem]"><Link className="hover:underline" href={`/events/${e.id}`}>{e.title}</Link></h2><p className="text-soft">{[words(e.kind), e.host, e.location ?? "Online"].filter(Boolean).join(" · ")}</p>{e.sponsor_name && <Badge tone="gold">Sponsored by {e.sponsor_name}</Badge>}</li>)}</ul> : <Empty title="No events are planned right now" />}<Pager page={l.page} size={l.size} total={l.total} href={(x) => `/events${query({ past: p.past, page: x })}`} /></div>;
}
