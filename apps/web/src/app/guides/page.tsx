import type { Metadata } from "next";
import { query, type PageOf } from "@afrivexis/shared";
import { ArticleList } from "@afrivexis/ui/article";
import { Empty, PageHead } from "@afrivexis/ui/ui";
import { need } from "@afrivexis/ui/lib/server";
export const metadata: Metadata = { title: "Guides and reports", description: "How to register, bid and trade, country by country, with sources and review dates.", alternates: { canonical: "/guides" } };
export default async function Guides({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const p = await searchParams;
  const [g, r] = await Promise.all([need<PageOf>(`/content${query({ kind: "guide", page: p.page })}`), need<PageOf>("/content?kind=report")]);
  return <div className="wrap max-w-4xl py-8"><PageHead title="Guides and reports" intro="Each one names its sources, who reviewed it and when." />{g.items.length ? <ArticleList list={g} href={(x) => `/guides?page=${x}`} /> : <Empty title="The first country guides are being reviewed"><p>We only publish a guide after a second person has checked it against the official source.</p></Empty>}
    {!!r.items.length && <section className="mt-10"><h2 className="mb-4">Research reports</h2><ArticleList list={r} href={() => "/guides"} /></section>}</div>;
}
