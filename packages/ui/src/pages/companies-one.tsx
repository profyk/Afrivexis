import type { Metadata } from "next";
import { COMPANY_TYPE, countryName, day, needAmount, OWNERSHIP, words, type Row } from "@afrivexis/shared";
import { CompanyActions } from "../company-actions";
import { Nation, Nations } from "../flag";
import Link from "../link";
import { Abroad, Level, price } from "../lists";
import { Gallery } from "../media";
import { CompanyExtractives } from "../extractives";
import { CompanyFarm } from "../farming";
import { CompanyTransport } from "../transport";
import { Report, Share } from "../report";
import { Labels } from "../story";
import { Badge, Facts, Note, Out, PageHead } from "../ui";
import { TrackRecord, WorkCard } from "../work";
import { SITE } from "../lib/env";
import { meta, need } from "../lib/server";

type P = { params: Promise<{ slug: string }> };
export async function generateMetadata({ params }: P): Promise<Metadata> { const c = await need(`/companies/${encodeURIComponent((await params).slug)}`); return { title: c.name, description: c.tagline ?? `${c.name} on Afrivexis`, alternates: { canonical: `/companies/${c.slug}` } }; }
export default async function Company({ params }: P) {
  const [c, m] = await Promise.all([need(`/companies/${encodeURIComponent((await params).slug)}`), meta()]);
  const region = m.regions.find((r: Row) => r.id === c.region_id)?.name;
  const fields = m.sector_fields.filter((f: Row) => c.sector_details[f.key] !== undefined), show = (f: Row) => { const v = c.sector_details[f.key]; return typeof v === "boolean" ? v ? "Yes" : "No" : Array.isArray(v) ? v.join(", ") : `${v}${f.unit ? ` ${f.unit}` : ""}`; };
  return <article className="wrap py-8"><PageHead back={{ href: "/companies", label: "Companies" }} title={c.name} intro={c.tagline} />
    <div className="mb-6 flex flex-wrap gap-2">{c.international && <Abroad from={c.country_code} />}<Level level={c.verification_level} />{c.institution_status === "pending" && <Badge tone="warn">Institution not confirmed</Badge>}{c.ownership_labels.map((x: string) => <Badge key={x} tone="info">{OWNERSHIP[x as keyof typeof OWNERSHIP]}</Badge>)}</div>
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]"><div className="min-w-0 space-y-8">
      {c.international && <Note title="This seller is outside Africa">Shipping, customs duty and VAT usually come on top of the price. Open a product to read what to check before you order.</Note>}
      {c.caution && <Note tone="bad" title="Be careful with this company">{c.caution.note}</Note>}
      {!!c.warnings?.length && <Note tone="warn" title="Watch out for these signs"><ul className="list-disc pl-5">{c.warnings.map((w: Row) => <li key={w.code}>{w.advice}</li>)}</ul></Note>}
      {c.sector_cautions.map((x: Row) => <Note key={x.name} title={`${x.name}: before you buy`}>{x.text}</Note>)}
      <p className="max-w-[42rem] whitespace-pre-line">{c.description}</p>
      {c.record && <section><h2 className="mb-3">Jobs followed on Afrivexis</h2><TrackRecord r={c.record} /><p className="mt-2"><Link className="link" href="/legal/job-rules">How we count</Link></p></section>}
      {!!c.showcases?.length && <section><h2 className="mb-3">Sites and finished work</h2><ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{c.showcases.map((w: Row) => <WorkCard key={w.id} w={w} />)}</ul></section>}
      {!!c.media?.length && <section><h2 className="mb-3">Pictures and videos</h2><Gallery media={c.media} /></section>}
      {!!fields.length && <section><h2 className="mb-3">What they can do</h2><Facts items={fields.map((f: Row) => [f.label, f.register_url ? <span key={f.key}>{show(f)}. <Out href={f.register_url}>Look it up: {f.register_name}</Out></span> : show(f)])} />{fields.some((f: Row) => f.register_url) && <p className="mt-3 text-soft">Stated by the company. Compare the name on the register with the name here, and use the contact details you find there.</p>}</section>}
      {!!c.needs?.length && <section><h2>What they are looking for</h2><ul className="rows mt-2">{c.needs.map((n: Row) => <li key={n.id} className="py-3"><strong>{n.title}</strong><p className="text-soft">{[needAmount(n), `in ${countryName(n.country_code)}`, n.needed_by && `by ${day(n.needed_by)}`].filter(Boolean).join(" · ")}</p>{n.details && <p className="whitespace-pre-line">{n.details}</p>}</li>)}</ul></section>}
      {!!c.offerings.length && <section><h2>Products and services</h2><ul className="rows mt-2">{c.offerings.map((o: Row) => <li key={o.id} className="py-3">{o.kind === "product" ? <Link className="font-semibold hover:underline" href={`/products/${o.id}`}>{o.name}</Link> : <strong>{o.name}</strong>}{o.price_from && <span className="font-medium"> {price(o)}</span>}{o.category && <span className="text-soft"> {o.category}</span>}<p>{o.description}</p>{!!o.media?.length && <div className="mt-3"><Gallery media={o.media} small /></div>}</li>)}</ul></section>}
      {c.farming && <CompanyFarm f={c.farming} />}
      {c.transport && <CompanyTransport t={c.transport} />}
      {c.extractives && <CompanyExtractives x={c.extractives} />}
      {!!c.stories?.length && <section><h2>Tutorials and news</h2><ul className="rows mt-2">{c.stories.map((s: Row) => <li key={s.slug} className="py-3"><p className="flex flex-wrap items-center gap-2"><Link className="font-semibold hover:underline" href={`/news/${s.slug}`}>{s.title}</Link><Labels s={s} /></p><p>{s.summary}</p></li>)}</ul></section>}
      {!!c.certifications.length && <section><h2>Certificates</h2><ul className="rows mt-2">{c.certifications.map((x: Row) => <li key={x.id} className="py-3"><strong>{x.name}</strong> {x.issuer && `from ${x.issuer}`} {x.valid_until && `until ${day(x.valid_until)}`} {x.checked || x.verified_at ? <Badge tone="good">Checked</Badge> : <Badge>Stated by the company</Badge>}</li>)}</ul></section>}
      {!!c.references.length && <section><h2>Past work</h2><p className="text-soft">Stated by the company.</p><ul className="rows mt-2">{c.references.map((r: Row) => <li key={r.id} className="py-3"><strong>{r.project}</strong> {[r.client_name, r.year].filter(Boolean).join(", ")}<p>{r.description}</p></li>)}</ul></section>}
      <section><h2>What we checked</h2><p className="mt-1">{c.level.name}. {c.level.means}</p>{!!c.checks.length && <ul className="rows mt-2">{c.checks.map((x: Row, i: number) => <li key={i} className="py-2.5">{x.what_was_checked ?? words(x.check_type)} <span className="text-soft">{x.method && words(x.method)} {x.checked_at && day(x.checked_at)}</span></li>)}</ul>}<p className="mt-2 text-soft">{c.disclaimer}</p></section>
    </div>
    <aside className="space-y-5"><div className="box"><CompanyActions c={c} /></div>
      <Facts items={[["Type", c.company_types.map((x: string) => COMPANY_TYPE[x as keyof typeof COMPANY_TYPE] ?? words(x)).join(", ")], ["Place", <Nation key="p" code={c.country_code}>{[c.city, region, countryName(c.country_code)].filter(Boolean).join(", ")}</Nation>], ["Works in", !!c.operating_countries.length && <Nations key="o" codes={c.operating_countries} />], ["Exports to", !!c.export_markets.length && <Nations key="x" codes={c.export_markets} />], ["Capacity", c.capacity], ["Smallest order", c.minimum_order], ["Export experience", c.export_experience], ["Size", c.size_range && `${c.size_range} people`], ["Since", c.founded_year], ["Languages", c.languages.join(", ")], ["Website", c.website && <Out key="w" href={c.website}>Visit website</Out>], ["Email", c.public_email && <a key="e" className="link" href={`mailto:${c.public_email}`}>{c.public_email}</a>], ["Phone", c.public_phone], ["Address", c.address], ["Registration", c.registration_number], ["Checks expire", c.verification_expires_on && day(c.verification_expires_on)]]} />
      <div className="flex flex-wrap gap-x-5 gap-y-2"><Report type="company" id={c.id} /><Share title={c.name} /></div></aside></div>
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify({ "@context": "https://schema.org", "@type": "Organization", name: c.name, description: c.tagline, url: `${SITE}/companies/${c.slug}` }).replace(/</g, "\\u003c") }} />
  </article>;
}
