import type { Metadata } from "next";
import Link from "@afrivexis/ui/link";
import { query, type PageOf } from "@afrivexis/shared";
import { ArticleList } from "@afrivexis/ui/article";
import { Empty, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Help", alternates: { canonical: "/help" } };
export default async function Help({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const p = await searchParams, l = await need<PageOf>(`/content${query({ kind: "help", q: p.q, size: 50 })}`);
  return <div className="wrap max-w-4xl py-8"><PageHead title="Help"><Link className="btn btn-line" href="/contact">Contact us</Link></PageHead><form role="search" className="mb-6 flex gap-2"><label htmlFor="q" className="sr-only">Search help</label><input id="q" name="q" type="search" className="field" placeholder="Search help" defaultValue={p.q} /><button className="btn btn-main">Search</button></form>{l.items.length ? <ArticleList list={l} href={(x) => `/help?page=${x}`} /> : <Empty title="Nothing found"><p><Link className="link" href="/contact">Ask us instead</Link></p></Empty>}</div>;
}
