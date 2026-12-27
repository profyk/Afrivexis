import type { Metadata } from "next";
import { countryName, AFRICA, CARRIED_BY, CARRY_BY, count, day, HOW_OFTEN, money, travels, type Row } from "@afrivexis/shared";
import { CompanyActions } from "../company-actions";
import { Nations } from "../flag";
import Link from "../link";
import { price } from "../lists";
import { Report, Share } from "../report";
import { CarrierIcon, carries, CompanyLevel, NoSupport, Papers, route } from "../transport";
import { Badge, Facts, Note, PageHead } from "../ui";
import { need } from "../lib/server";

type P = { params: Promise<{ id: string }> };
const load = async (p: P["params"]) => need(`/transport/${encodeURIComponent((await p).id)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const t = await load(params); return { title: `${t.title}, ${t.company}`, description: `${route(t)}. ${t.description.slice(0, 130)}`, alternates: { canonical: `/transport/${t.id}` } }; }
export default async function TransportOne({ params }: P) {
  const t = await load(params), goes = travels(t.mode), trade = goes && t.from_country !== t.to_country && [t.from_country, t.to_country].every((c) => AFRICA.includes(c));
  return <article className="wrap py-8"><div className="mb-3"><CarrierIcon mode={t.mode} big /></div><PageHead back={{ href: "/transport", label: "Find transport" }} title={t.title} intro={<>Offered by <Link className="link" href={`/companies/${t.slug}`}>{t.company}</Link></>} />
    <div className="mb-6 flex flex-wrap gap-2"><Badge tone="good">Papers confirmed</Badge><CompanyLevel level={t.verification_level} />{t.dangerous_goods && <Badge tone="warn">Dangerous goods</Badge>}{t.cross_border && <Badge tone="info">Crosses a border</Badge>}</div>
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]"><div className="min-w-0 space-y-8">
      {t.caution && <Note tone="bad" title="Be careful with this company">{t.caution.note}</Note>}
      {!!t.warnings?.length && <Note tone="warn" title="Watch out for these signs"><ul className="list-disc pl-5">{t.warnings.map((w: Row) => <li key={w.code}>{w.advice}</li>)}</ul></Note>}
      <p className="max-w-[42rem] whitespace-pre-line">{t.description}</p>
      <section><h2 className="mb-3">Details</h2><Facts items={[[goes ? "Route" : "Where", route(t)], [goes ? "Passes through" : "Also serves", !!t.through.length && <Nations key="t" codes={t.through} />], ["Kind of service", CARRY_BY[t.mode as keyof typeof CARRY_BY]], ["How often", goes && HOW_OFTEN[t.frequency as keyof typeof HOW_OFTEN]], [goes ? "Carries" : "Takes", carries(t)], ["Equipment", t.vehicles], ["Heaviest load", t.max_load_tonnes && `${count(t.max_load_tonnes)} tonnes`], ["Who does the work", CARRIED_BY[t.carried_by as keyof typeof CARRIED_BY]], ["Follow the load", t.tracking && "Yes"], ["Insurance for the load", t.insured ? "Yes, ask to see the policy" : "Not stated. Arrange your own."], ["Last changed", day(t.updated_at)]]} /><p className="mt-3 text-soft">Stated by the company. We confirmed its papers, not the quality of its service.</p>{trade && <p className="mt-2"><Link className="link" href={`/trade?made_in=${t.from_country}&to=${t.to_country}`}>See what African trade agreements say about goods between {countryName(t.from_country)} and {countryName(t.to_country)}</Link></p>}</section>
      <section><h2>Papers we confirmed</h2><Papers list={t.papers} /><NoSupport /><p className="mt-2"><Link className="link" href="/transport/rules">All rules for transport companies</Link></p></section>
    </div>
    <aside className="space-y-5"><div className="box space-y-4"><p><strong className="font-head block text-[1.5rem] leading-tight">{t.price_from ? `From ${money(t.price_from, t.currency)}` : "Ask for a price"}</strong>{t.price_from && t.price_unit && <span className="text-soft">{price(t).split(money(t.price_from, t.currency))[1]}</span>}</p><CompanyActions c={{ id: t.organisation_id, slug: t.slug, name: t.company, country_code: t.country_code }} transport={{ id: t.id, name: t.title }} /><p className="text-[.95rem] text-soft">You agree on terms and pay the company directly. Afrivexis does not carry or clear goods, is not part of the contract and never holds money.</p></div>
      {(t.cross_border || t.mode === "clearing") && <Note tone="warn" title="Asked to pay so that goods are released?">People pretend to be customs officials. Phone the company or SARS on a number you looked up yourself before you pay anybody.</Note>}
      <Note title="Before you agree"><ul className="list-disc space-y-1 pl-5"><li>Ask to see the licence or permit again. Papers can change.</li><li>Agree in writing who pays when goods are lost or late.</li><li>Say so when goods are dangerous, also batteries and gas.</li><li>Ask what the company pays for lost goods. The law often sets a low limit, so insure valuable goods.</li></ul></Note>
      <div className="flex flex-wrap gap-x-5 gap-y-2"><Report type="company" id={t.organisation_id} /><Share title={t.title} /></div></aside></div>
  </article>;
}
