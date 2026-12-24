import type { Metadata } from "next";
import type { Row } from "@afrivexis/shared";
import { GapCard, NoPromise } from "@afrivexis/ui/gaps";
import Link from "@afrivexis/ui/link";
import { need, site } from "@afrivexis/ui/lib/server";
import { Empty, PageHead } from "@afrivexis/ui/ui";

type P = { searchParams: Promise<Record<string, string | undefined>> };
export const metadata: Metadata = { title: "Gaps to fill", description: "What Africa buys from far away and could make here, with official figures, the jobs it needs and first steps.", alternates: { canonical: "/gaps" } };
export default async function Gaps({ searchParams }: P) {
  const asked = (await searchParams).sector, [all, s] = await Promise.all([need<Row[]>("/gaps"), site()]);
  const industries = [...new Map(all.map((g) => [g.industry_code, g.industry])).entries()].sort((a, b) => a[1].localeCompare(b[1]));
  const gaps = asked ? all.filter((g) => g.sector_code === asked || g.industry_code === asked) : all;
  const chip = (href: string, label: string, on: boolean) => <li key={href}><Link href={href} aria-current={on ? "page" : undefined} className={`btn btn-small ${on ? "btn-main" : "btn-line"}`}>{label}</Link></li>;
  return <div className="wrap py-8"><PageHead title="Gaps to fill" intro="Things we buy from far away, sell raw or still go without. Each one shows the figures, what you could make, the jobs it needs and how to start small." />
    {s.fields["home.quote"] && <p className="font-head mb-7 rounded-[14px] bg-sun px-6 py-5 text-[clamp(1.4rem,1.1rem+1.4vw,2rem)] font-semibold leading-tight text-head">{s.fields["home.quote"]}</p>}
    <nav aria-label="Industries"><ul className="mb-6 flex flex-wrap gap-2">{chip("/gaps", "All industries", !asked)}{industries.map(([code, name]) => chip(`/gaps?sector=${code}`, name, asked === code))}</ul></nav>
    {gaps.length ? <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{gaps.map((g) => <GapCard key={g.id} g={g} />)}</ul> : <Empty title="No gaps here yet"><p><Link className="link" href="/gaps">See every gap</Link>, or <Link className="link" href="/contact">tell us about one</Link>.</p></Empty>}
    <div className="mt-10 space-y-4"><p>Do you know a gap we have missed? <Link className="link" href="/contact">Tell us about it</Link>.</p><NoPromise /></div></div>;
}
