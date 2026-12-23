import type { Metadata } from "next";
import Link from "@/components/link";
import { BUSINESS_STAGE, day, INVESTOR, money, SUPPORT, type Row } from "@afrivexis/shared";
import { Badge, Facts, Note, Out, PageHead } from "@/components/ui";
import { meta, need } from "@/lib/server";
type P = { params: Promise<{ slug: string }> };
const load = async (p: P["params"]) => need(`/investment/directory/${encodeURIComponent((await p).slug)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const i = await load(params); return { title: i.name, description: i.about.slice(0, 150), alternates: { canonical: `/investment/${i.slug}` } }; }
export default async function Investor({ params }: P) {
  const [i, m] = await Promise.all([load(params), meta()]), names = (l: string[], o: Row) => l.map((x) => o[x] ?? x).join(", ");
  return <article className="wrap py-8"><PageHead back={{ href: "/investment", label: "Investors" }} title={i.name}>{i.apply_url && <Out className="btn btn-main" href={i.apply_url}>Apply on their site</Out>}</PageHead><div className="mb-6 flex flex-wrap gap-2"><Badge tone="info">{INVESTOR[i.kind as keyof typeof INVESTOR]}</Badge>{i.checked_on && <Badge tone="good">Facts checked {day(i.checked_on)}, until {day(i.check_expires_on)}</Badge>}</div>
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]"><div className="space-y-8"><p className="max-w-[42rem] whitespace-pre-line">{i.about}</p>{i.offers && <section><h2>What they offer</h2><p className="mt-2 max-w-[42rem] whitespace-pre-line">{i.offers}</p></section>}{i.how_to_apply && <section><h2>How to apply</h2><p className="mt-2 max-w-[42rem] whitespace-pre-line">{i.how_to_apply}</p></section>}
      {!!i.checks?.length && <section><h2>What we checked</h2><ul className="rows mt-2">{i.checks.map((c: Row) => <li key={c.title} className="py-2.5">{c.title} {c.checked_at && <span className="text-soft">{day(c.checked_at)}</span>}</li>)}</ul></section>}
      <Note tone="warn" title="Before you agree to anything">{typeof i.risks === "string" ? i.risks : <ul className="list-disc pl-5">{(i.risks ?? []).map((r: string) => <li key={r}>{r}</li>)}</ul>}</Note></div>
      <aside className="space-y-5"><Facts items={[["Amount", i.amount_max && `${money(i.amount_min, i.currency)} to ${money(i.amount_max, i.currency)}`], ["Offers", names(i.instruments, SUPPORT)], ["Stages", names(i.stages, BUSINESS_STAGE)], ["Sectors", i.sector_ids.map((x: string) => m.sectors.find((s: Row) => s.id === x)?.name).filter(Boolean).join(", ")], ["Countries", i.country_codes.map((x: string) => m.countries.find((c: Row) => c.code === x)?.name ?? x).join(", ")], ["Next intake", i.next_intake && day(i.next_intake)], ["Legal name", i.legal_name], ["Licence", i.licence], ["Fund size", i.fund_size], ["Website", i.website && <Out key="w" href={i.website}>Visit website</Out>]]} />{m.features.investment && <Link className="btn btn-main w-full" href="/orgs">Contact them with your business case</Link>}</aside></div></article>;
}
