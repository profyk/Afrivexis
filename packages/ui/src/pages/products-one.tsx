import type { Metadata } from "next";
import { CONDITION, day, DELIVERY_TERMS, money, plural, type Row } from "@afrivexis/shared";
import { CompanyActions } from "../company-actions";
import { Nation, Nations } from "../flag";
import Link from "../link";
import { Abroad, Level, price, ProductCard } from "../lists";
import { Gallery } from "../media";
import { Report, Share } from "../report";
import { TradeNotAdvice, TradeRoute, TradeRule } from "../trade";
import { Badge, Facts, Note, Out, PageHead } from "../ui";
import { need, site } from "../lib/server";

type P = { params: Promise<{ id: string }> };
const load = async (p: P["params"]) => need(`/products/${encodeURIComponent((await p).id)}`);
export async function generateMetadata({ params }: P): Promise<Metadata> { const p = await load(params); return { title: `${p.name} from ${p.company}`, description: p.description?.slice(0, 160) ?? `${p.name} on Afrivexis`, alternates: { canonical: `/products/${p.id}` } }; }
export default async function Product({ params }: P) {
  const [p, s] = await Promise.all([load(params), site()]), away = p.international, checks: Row[] = s.fields["products.import_checks"] ?? [];
  return <article className="wrap py-8"><PageHead back={{ href: "/products", label: "Products and machinery" }} title={p.name} intro={<>Sold by <Link className="link" href={`/companies/${p.slug}`}>{p.company}</Link></>} />
    <div className="mb-6 flex flex-wrap gap-2">{away && <Abroad from={p.country_code} />}<Level level={p.verification_level} />{p.condition && <Badge tone={p.condition === "new" ? "plain" : "warn"}>{CONDITION[p.condition as keyof typeof CONDITION]}</Badge>}</div>
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]"><div className="min-w-0 space-y-8">
      {p.caution && <Note tone="bad" title="Be careful with this company">{p.caution.note}</Note>}
      {!!p.warnings?.length && <Note tone="warn" title="Watch out for these signs"><ul className="list-disc pl-5">{p.warnings.map((w: Row) => <li key={w.code}>{w.advice}</li>)}</ul></Note>}
      {p.sector_caution && <Note title="Before you buy">{p.sector_caution}{p.looked_at && " We looked at what this page says. We did not test the product."}</Note>}
      {away && p.condition !== "new" && <Note tone="warn" title="Used goods may be stopped at the border">South Africa asks for an import permit for every used or repaired item, and often refuses it when the item is made locally. Other African countries have their own limits. Get the permit before you pay. <Out href="https://itac.org.za/pages/services/import-control">Read the official page</Out></Note>}
      {!!p.media?.length && <section><h2 className="sr-only">Pictures and videos</h2><Gallery media={p.media} /></section>}
      {p.description && <p className="max-w-[42rem] whitespace-pre-line">{p.description}</p>}
      <section><h2 className="mb-3">Details</h2><Facts items={[["Kind", p.category], ["Industry", p.sector && <Link key="s" className="link" href={`/sectors/${p.sector_code}`}>{p.sector}</Link>], ["Made in", p.made_in && <Nation key="m" code={p.made_in} />], ["Smallest order", p.minimum_order], ["Ready to send in", p.lead_time_days != null && plural(p.lead_time_days, "day")], ["Delivers to", !!p.delivers_to.length && <Nations key="d" codes={p.delivers_to} />], ["The price covers", p.delivery_terms && DELIVERY_TERMS[p.delivery_terms as keyof typeof DELIVERY_TERMS]], ["HS code", p.hs_code], ["Warranty", p.warranty], ["Parts and repairs", p.after_sales], ["Last changed", day(p.updated_at)]]} /><p className="mt-3 text-soft">Stated by the seller.{away && " We checked the company, not the quality of the product."}</p></section>
      {p.trade && (p.made_in || !!p.delivers_to.length) && <section><h2 className="mb-3">African trade rules</h2><TradeRoute t={p.trade} proof={p.origin_proof} seller={p.company} />{!!p.trade.rules.length && <details className="mt-4"><summary className="inline-block py-1.5 font-semibold text-blue">What buyer and seller need to do</summary><ul className="rows">{p.trade.rules.map((r: Row) => <TradeRule key={r.title} r={r} />)}</ul></details>}<div className="mt-3"><TradeNotAdvice /></div></section>}
      {away && !!p.african.length && <section><h2>African suppliers of something similar</h2><p className="mb-4 mt-1 text-soft">Compare these first. The goods are closer, and you may save the import costs.</p><ul className="grid gap-4 sm:grid-cols-2">{p.african.map((x: Row) => <ProductCard key={x.id} p={x} />)}</ul></section>}
      {away && <section><h2>Before you buy from abroad</h2><ol className="rows mt-2">{checks.map((c, i) => <li key={c.title} className="flex gap-4 py-4"><span aria-hidden className="font-head flex size-9 shrink-0 items-center justify-center rounded-full bg-navy font-semibold text-white">{i + 1}</span><p><strong className="block">{c.title}</strong>{c.text} {c.url && <Out href={c.url}>Read the official page</Out>}</p></li>)}</ol></section>}
    </div>
    <aside className="space-y-5"><div className="box space-y-4"><p><strong className="font-head block text-[1.5rem] leading-tight">{p.price_from ? `From ${money(p.price_from, p.currency)}` : "Ask for a price"}</strong>{p.price_from && p.price_unit && <span className="text-soft">{price(p).split(money(p.price_from, p.currency))[1]}</span>}</p>{away && p.delivery_terms !== "DDP" && <p className="text-[.95rem] text-soft">Import duty, VAT and other costs at the border are extra.</p>}<CompanyActions c={{ id: p.organisation_id, slug: p.slug, name: p.company, country_code: p.country_code, international: p.international }} product={{ id: p.id, name: p.name }} /><p className="text-[.95rem] text-soft">You agree on terms and pay the seller directly. Afrivexis is not part of the sale and never holds money.</p></div>
      <div className="flex flex-wrap gap-x-5 gap-y-2"><Report type="company" id={p.organisation_id} /><Share title={p.name} /></div></aside></div>
  </article>;
}
