import type { Metadata } from "next";
import Link from "@/components/link";
import { BUSINESS_STAGE, INVESTOR, opts, query, SUPPORT, type PageOf, type Row } from "@afrivexis/shared";
import { Filters, Pick } from "@/components/filters";
import { Found, InvestorRow } from "@/components/lists";
import { Empty, Note, PageHead, Pager } from "@/components/ui";
import { meta, need } from "@/lib/server";
export const metadata: Metadata = { title: "Investors, incubators and accelerators", description: "Find investors and support programmes by sector, stage and country. Each one runs its own page and we check the key facts.", alternates: { canonical: "/investment" } };
const KEYS = ["q", "kind", "country", "sector_id", "stage", "instrument"];
export default async function Investment({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const p = await searchParams, f = Object.fromEntries(KEYS.map((k) => [k, p[k]]).filter(([, v]) => v)), m = await meta(), l = await need<PageOf>(`/investment/directory${query({ ...f, page: p.page })}`);
  return <div className="wrap py-8"><PageHead title="Investors, incubators and accelerators" intro="They write their own pages. We check the key facts on both sides and bring people together."><Link className="btn btn-main" href="/portal/investors">Run an investor page</Link>{m.features.investment && <Link className="btn btn-line" href="/orgs">Show your business to investors</Link>}</PageHead>
    <div className="finder"><Filters action="/investment" search={{ value: p.q, label: "Name or interest" }} active={Object.keys(f).some((k) => k !== "q")}><Pick name="kind" label="Kind" value={p.kind} options={opts(INVESTOR)} /><Pick name="sector_id" label="Sector" value={p.sector_id} options={m.sectors.filter((s: Row) => !s.parent_id).map((s: Row) => ({ value: s.id, label: s.name }))} /><Pick name="stage" label="Business stage" value={p.stage} options={opts(BUSINESS_STAGE)} /><Pick name="instrument" label="What they offer" value={p.instrument} options={opts(SUPPORT)} /></Filters><div className="min-w-0">
    <Found n={l.total} what={["page", "pages"]} />{l.items.length ? <ul className="rows">{l.items.map((i) => <InvestorRow key={i.id} i={i} />)}</ul> : <Empty title="No pages match yet"><p>Sign in to see pages that are open to members only.</p></Empty>}<Pager page={l.page} size={l.size} total={l.total} href={(x) => `/investment${query({ ...f, page: x })}`} /></div></div>
    <div className="mt-10"><Note title="What Afrivexis does and does not do">We check facts and make introductions. We never hold money, set terms or recommend an investment. Get your own legal and financial advice before you sign anything.</Note></div></div>;
}
