import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { opts, query, WORK_KIND, WORK_STAGE, type PageOf } from "@afrivexis/shared";
import { Empty, PageHead, Pager } from "@afrivexis/ui/ui";
import { WorkCard } from "@afrivexis/ui/work";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Sites and finished work", description: "Industrial sites, road construction, buildings and completed work by African businesses. A person looks at each one first.", alternates: { canonical: "/work" } };
export default async function Work({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const p = await searchParams, kind = p.kind && p.kind in WORK_KIND ? p.kind : undefined, stage = p.stage && p.stage in WORK_STAGE ? p.stage : undefined, l = await need<PageOf>(`/showcases${query({ kind, stage, page: p.page, size: 18 })}`);
  const row = (list: { value: string; label: string }[], now: string | undefined, to: (v: string) => string, label: string) => <nav aria-label={label}><ul className="mb-4 flex flex-wrap gap-2">{list.map((t) => <li key={t.value}><Link aria-current={(now ?? "") === t.value ? "page" : undefined} className="btn btn-line btn-small aria-[current=page]:bg-navy aria-[current=page]:text-white" href={to(t.value)}>{t.label}</Link></li>)}</ul></nav>;
  return <div className="wrap py-8"><PageHead title="Sites and finished work" intro="Factories, roads, buildings and deliveries by businesses on Afrivexis. “Finish confirmed” means the client or our team confirmed the job here."><Link className="btn btn-line" href="/portal/post">Show your work</Link></PageHead>
    {row([{ value: "", label: "Everything" }, ...opts(WORK_STAGE)], stage, (v) => `/work${query({ stage: v, kind })}`, "What it shows")}{row([{ value: "", label: "All kinds" }, ...opts(WORK_KIND)], kind, (v) => `/work${query({ stage, kind: v })}`, "Kind")}
    <h2 className="sr-only">Results</h2>{l.items.length ? <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{l.items.map((w) => <WorkCard key={w.id} w={w} />)}</ul> : <Empty title="Nothing here yet"><p>Did you build, make or deliver something? <Link className="link" href="/portal/post">Show it from the merchant portal</Link></p></Empty>}
    <Pager page={l.page} size={l.size} total={l.total} href={(x) => `/work${query({ kind, stage, page: x })}`} /></div>;
}
