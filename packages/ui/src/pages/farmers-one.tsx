import type { Metadata } from "next";
import { day, HANDOVER, money, PRODUCE, QUALITY, query, type Row } from "@afrivexis/shared";
import { CompanyActions } from "../company-actions";
import { amount, CHECKED, FarmRule, ready, whereabouts } from "../farming";
import { Tile } from "../icon";
import { Nations } from "../flag";
import Link from "../link";
import { price } from "../lists";
import { Gallery } from "../media";
import { Report, Share } from "../report";
import { TradeNotAdvice, TradeRoute } from "../trade";
import { CompanyLevel, Papers } from "../transport";
import { Badge, Facts, Note, PageHead } from "../ui";
import { meta, need } from "../lib/server";

type P = { params: Promise<{ id: string }> };
const load = async (p: P["params"]) => need(`/farming/${encodeURIComponent((await p).id)}`);
/** The load a truck needs for this kind. */
const LOAD: Record<string, string> = { livestock: "livestock", poultry: "livestock", meat: "refrigerated", dairy: "refrigerated", grain: "bulk" };
export async function generateMetadata({ params }: P): Promise<Metadata> { const f = await load(params); return { title: `${f.name} from ${f.company}`, description: `${amount(f)}, ${whereabouts(f)}. ${ready(f)}.`, alternates: { canonical: `/farmers/${f.id}` } }; }
export default async function Harvest({ params }: P) {
  const [f, m] = await Promise.all([load(params), meta()]), animals = ["livestock", "poultry"].includes(f.kind);
  return <article className="wrap py-8"><div className="mb-3"><Tile icon="leaf-outline" look="green" big /></div><PageHead back={{ href: "/farmers", label: "Buy from farmers" }} title={f.name} intro={<>Sold by <Link className="link" href={`/companies/${f.slug}`}>{f.company}</Link>, {whereabouts(f)}</>} />
    <div className="mb-6 flex flex-wrap gap-2"><Badge tone={new Date(f.available_from) <= new Date() ? "good" : "info"}>{ready(f)}</Badge>{CHECKED.includes(f.kind) && <Badge tone="good">Papers confirmed</Badge>}<CompanyLevel level={f.verification_level} /></div>
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]"><div className="min-w-0 space-y-8">
      {f.caution && <Note tone="bad" title="Be careful with this company">{f.caution.note}</Note>}
      {!!f.warnings?.length && <Note tone="warn" title="Watch out for these signs"><ul className="list-disc pl-5">{f.warnings.map((w: Row) => <li key={w.code}>{w.advice}</li>)}</ul></Note>}
      {!!f.media?.length && <section><h2 className="sr-only">Pictures and videos</h2><Gallery media={f.media} /></section>}
      {f.description && <p className="max-w-[42rem] whitespace-pre-line">{f.description}</p>}
      <section><h2 className="mb-3">Details</h2><Facts items={[["Kind", PRODUCE[f.kind as keyof typeof PRODUCE]], ["How much", amount(f)], ["Class", f.quality && QUALITY[f.quality as keyof typeof QUALITY]], ["Packed", f.pack], ["Ready", `${day(f.available_from)} to ${day(f.available_until)}`], ["Near", whereabouts(f)], ["Moving it", HANDOVER[f.handover as keyof typeof HANDOVER]], ["Kept cold", f.cold_store && "Yes"], ["Who grows it", f.several_farms && "Several farms that sell together"], ["Animals healthy", f.healthy_on && `The owner said so on ${day(f.healthy_on)}`], ["Proof of the claim", f.claim_proof], ["Can go to", !!f.exports_to.length && <Nations key="x" codes={f.exports_to} />], ["Last changed", day(f.updated_at)]]} /><p className="mt-3 text-soft">Stated by the farm. The farm shares its exact place with you after you have spoken, because animals and equipment get stolen.</p></section>
      {!!f.papers.length && <section><h2>Papers we confirmed</h2><Papers list={f.papers} /></section>}
      {!!f.rules.length && <section><h2>What the law says</h2><ul className="rows mt-2">{f.rules.slice(0, 2).map((r: Row) => <FarmRule key={r.code} r={r} />)}</ul>{f.rules.length > 2 && <details><summary className="inline-block py-1.5 font-semibold text-blue">{f.rules.length - 2} more</summary><ul className="rows">{f.rules.slice(2).map((r: Row) => <FarmRule key={r.code} r={r} />)}</ul></details>}<p className="mt-2 text-[.95rem] text-soft">Information, not legal advice.</p></section>}
      {f.trade && <section><h2 className="mb-3">African trade rules</h2><TradeRoute t={f.trade} seller={f.company} /><div className="mt-3"><TradeNotAdvice /></div></section>}
    </div>
    <aside className="space-y-5"><div className="box space-y-4"><p><strong className="font-head block text-[1.5rem] leading-tight">{f.price_from ? `From ${money(f.price_from, f.currency)}` : "Ask for a price"}</strong>{f.price_from && f.price_unit && <span className="text-soft">{price(f).split(money(f.price_from, f.currency))[1]}</span>}</p><CompanyActions c={{ id: f.organisation_id, slug: f.slug, name: f.company, country_code: f.country_code }} produce={{ id: f.id, name: f.name }} />
        {m.features.transport && f.handover !== "deliver" && <Link className="btn btn-line w-full" href={`/transport${query({ from: f.town, goods: LOAD[f.kind] ?? (f.cold_store ? "refrigerated" : "general") })}`}>Find a truck from {f.town}</Link>}<p className="text-[.95rem] text-soft">You agree on terms and pay the farm directly. Afrivexis is not part of the sale and never holds money.</p></div>
      <Note title="Before you pay"><ul className="list-disc space-y-1 pl-5"><li>See the goods, or ask someone you trust to look.</li><li>Be careful when the price is far below the others.</li><li>Call the farm on a number you found yourself before you pay into a bank account.</li>{animals && <li>Ask for the written proof that the animals belong to the seller, and keep it.</li>}{f.kind === "livestock" && <li>Keep new animals apart from your own for at least 28 days.</li>}</ul></Note>
      <div className="flex flex-wrap gap-x-5 gap-y-2"><Report type="company" id={f.organisation_id} /><Share title={`${f.name}, ${amount(f)}`} /></div></aside></div>
  </article>;
}
