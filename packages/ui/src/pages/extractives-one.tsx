import type { Metadata } from "next";
import { count, day, money, offerLabels, VOLUME, type Row } from "@afrivexis/shared";
import { CompanyActions } from "../company-actions";
import { amount, checksFor, handover, NotAdvice, work, WorkIcon } from "../extractives";
import Link from "../link";
import { price } from "../lists";
import { Report, Share } from "../report";
import { CompanyLevel, Papers } from "../transport";
import { Badge, Facts, Note, PageHead } from "../ui";
import { need } from "../lib/server";

type P = { params: Promise<{ id: string }> };
const load = async (p: P["params"]) => need(`/extractives/${encodeURIComponent((await p).id)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const a = await load(params); return { title: `${a.title}, ${a.company}`, description: `${work(a)}. ${a.description.slice(0, 130)}`, alternates: { canonical: `/mining-oil-gas/${a.id}` } }; }
export default async function ExtractiveOne({ params }: P) {
  const a = await load(params), goods = !!a.delivery, fuel = ["fuel_bulk", "lpg"].includes(a.activity);
  return <article className="wrap py-8"><div className="mb-3"><WorkIcon field={a.field} big /></div><PageHead back={{ href: "/mining-oil-gas", label: "Mining, oil and gas" }} title={a.title} intro={<>Offered by <Link className="link" href={`/companies/${a.slug}`}>{a.company}</Link></>} />
    <div className="mb-6 flex flex-wrap gap-2"><Badge tone="info">{work(a)}</Badge><Badge tone="good">Papers confirmed</Badge><CompanyLevel level={a.verification_level} /></div>
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]"><div className="min-w-0 space-y-8">
      {a.caution && <Note tone="bad" title="Be careful with this company">{a.caution.note}</Note>}
      {!!a.warnings?.length && <Note tone="warn" title="Watch out for these signs"><ul className="list-disc pl-5">{a.warnings.map((w: Row) => <li key={w.code}>{w.advice}</li>)}</ul></Note>}
      <p className="max-w-[42rem] whitespace-pre-line">{a.description}</p>
      <section><h2 className="mb-3">Details</h2><Facts items={[["Offers", offerLabels(a.activity, a.offers)], ["Place", [a.place, a.region].filter(Boolean).join(", ")], ["Quality", a.grade], ["Tested by", goods && (a.tested_by ?? "Not stated. Ask for a test report.")], ["Most in a month", amount(a) && `${count(a.monthly_volume)} ${VOLUME[a.volume_unit as keyof typeof VOLUME]}`], ["Smallest order", a.minimum_order], ["How you get it", handover(a)], ["Last changed", day(a.updated_at)]]} /><p className="mt-3 text-soft">Stated by the company. A person at Afrivexis looked at this advert on {day(a.looked_at_on)}.</p></section>
      <section><h2>Before you pay</h2><ol className="rows mt-2">{checksFor(a.activity).map((c, i) => <li key={c} className="flex gap-4 py-4"><span aria-hidden className="font-head flex size-9 shrink-0 items-center justify-center rounded-full bg-navy font-semibold text-white">{i + 1}</span><p className="self-center">{c}</p></li>)}</ol></section>
      <section><h2>Papers we confirmed</h2><Papers list={a.papers} /><NotAdvice /><p className="mt-2"><Link className="link" href="/mining-oil-gas/rules">All rules for mining, oil and gas</Link></p></section>
    </div>
    <aside className="space-y-5"><div className="box space-y-4"><p><strong className="font-head block text-[1.5rem] leading-tight">{a.price_from ? `From ${money(a.price_from, a.currency)}` : "Ask for a price"}</strong>{a.price_from && a.price_unit && <span className="text-soft">{price(a).split(money(a.price_from, a.currency))[1]}</span>}</p><CompanyActions c={{ id: a.organisation_id, slug: a.slug, name: a.company, country_code: a.country_code }} extractive={{ id: a.id, name: a.title, goods }} /><p className="text-[.95rem] text-soft">You agree on terms and pay the company directly. Afrivexis is not part of the sale, never holds money and never recommends an investment.</p></div>
      {goods && <Note title="Do you need it moved?"><Link className="link" href={fuel ? "/transport?dangerous=true" : "/transport?goods=bulk"}>{fuel ? "Find a carrier that may move fuel and gas" : "Find transport for loose goods"}</Link></Note>}
      <div className="flex flex-wrap gap-x-5 gap-y-2"><Report type="company" id={a.organisation_id} /><Share title={a.title} /></div></aside></div>
  </article>;
}
