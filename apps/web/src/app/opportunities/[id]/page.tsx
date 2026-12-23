import type { Metadata } from "next";
import Link from "@/components/link";
import { day, moment, money, ORG_KIND, PAY, STAGE, STATUS, TYPES, words as say, type Row } from "@afrivexis/shared";
import { CATEGORY, Level, value } from "@/components/lists";
import { Gallery } from "@/components/media";
import { OpportunityActions } from "@/components/opportunity-actions";
import { Report, Share } from "@/components/report";
import { Badge, Closing, Facts, Note, Out, PageHead, Status } from "@/components/ui";
import { meta, need, words } from "@/lib/server";

type P = { params: Promise<{ id: string }> };
export async function generateMetadata({ params }: P): Promise<Metadata> {
  const { id } = await params, o = await need(`/opportunities/${encodeURIComponent(id)}`);
  return { title: o.title, description: `${o.buyer_name}. ${o.closes_at ? `Closes ${day(o.closes_at)}. ` : ""}${o.description.slice(0, 120)}`, alternates: { canonical: `/opportunities/${o.id}` }, robots: ["closed", "cancelled"].includes(o.status) ? { index: false } : undefined };
}
export default async function Opportunity({ params }: P) {
  const { id } = await params;
  const [o, m, { t }] = await Promise.all([need(`/opportunities/${encodeURIComponent(id)}`), meta(), words()]);
  const region = m.regions.find((r: Row) => r.id === o.region_id)?.name, country = m.countries.find((c: Row) => c.code === o.country_code)?.name;
  const over = ["closed", "cancelled", "suspended", "archived"].includes(o.status);
  return <article className="wrap py-8"><PageHead back={{ href: `/opportunities?category=${o.category}`, label: CATEGORY[o.category] }} title={o.title} intro={o.buyer_name} />
    <div className="mb-6 flex flex-wrap gap-2"><Badge tone="info">{TYPES[o.category]?.[o.type] ?? say(o.type)}</Badge>{o.official ? <Badge tone="good">Official publisher</Badge> : <Status value={o.status} />}{!over && <Closing at={o.closes_at} />}{o.status === "closed" && o.official && <Status value="closed" />}</div>
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]"><div className="min-w-0 space-y-8">
      {o.caution && <Note tone="bad" title="Be careful with this one">{o.caution}</Note>}
      {!!o.warnings?.length && <Note tone="warn" title="Watch out for these signs"><ul className="list-disc pl-5">{o.warnings.map((w: Row | string) => <li key={typeof w === "string" ? w : w.code}>{typeof w === "string" ? w : w.advice}</li>)}</ul><p className="mt-2"><Link className="link" href="/safety">How to stay safe</Link></p></Note>}
      {over && <Note tone="warn" title={`${STATUS[o.status]?.label}. ${STATUS[o.status]?.means}`} />}
      <section><h2 className="sr-only">Description</h2><p className="max-w-[42rem] whitespace-pre-line">{o.description || "The notice gives no description. Open the original to read it in full."}</p></section>
      {!!o.media?.length && <section><h2 className="mb-3">Pictures and videos</h2><Gallery media={o.media} /></section>}
      {o.eligibility && <section><h2>Who can apply</h2><p className="mt-2 max-w-[42rem] whitespace-pre-line">{o.eligibility}</p></section>}
      {!!o.requirements.length && <section><h2>What you need</h2><ul className="rows mt-3">{o.requirements.map((r: Row) => <li key={r.id ?? r.description} className="flex justify-between gap-4 py-2.5"><span>{r.description}</span>{r.mandatory && <Badge tone="warn">Compulsory</Badge>}</li>)}</ul></section>}
      <section><h2>How to apply</h2><p className="mt-2 max-w-[42rem] whitespace-pre-line">{[o.submission_method, o.submission_instructions].filter(Boolean).join(". ") || (o.accepts_applications ? "Sign in and answer here on Afrivexis." : "Follow the steps in the original notice.")}</p>{o.contact_details && <p className="mt-2 whitespace-pre-line">{o.contact_details}</p>}
        {!o.accepts_applications && <p className="mt-3 text-soft">{o.official ? "Afrivexis helps this official notice reach more people. It does not receive applications. Apply through the official process." : "Afrivexis does not receive applications for this listing."} You should never have to pay to apply.</p>}</section>
      {!!o.documents.length && <section><h2>Documents</h2><ul className="mt-2 space-y-2">{o.documents.map((d: Row) => <li key={d.id ?? d.url}><Out href={d.url}>{d.title ?? d.name}</Out></li>)}</ul></section>}
      {!!o.awards.length && <section><h2>Who won</h2><ul className="rows mt-2">{o.awards.map((a: Row) => <li key={a.id} className="py-2.5"><strong>{a.winner_name}</strong>{a.amount && `, ${money(a.amount, a.currency)}`}, awarded {day(a.awarded_on)}. <Out href={a.notice_url}>{a.notice_url ? "Award notice" : ""}</Out></li>)}</ul></section>}
      {!!o.history.length && <section><h2>Changes</h2><ul className="rows mt-2">{o.history.map((h: Row, i: number) => <li key={i} className="py-2.5"><span className="text-soft">{moment(h.created_at)}</span> {h.note}</li>)}</ul></section>}
    </div>
    <aside className="space-y-5"><div className="box space-y-5">{o.own_offer ? <p className="text-[.95rem] text-soft">This is the merchant’s own offer, so there is no notice elsewhere. Never pay to apply.</p> : <><Out href={o.source_url} className="btn btn-gold w-full">{t("opp.source")}</Out><p className="text-[.95rem] text-soft">{t("opp.check_first")}</p></>}<OpportunityActions o={o} /></div>
      <Facts items={[[t("opp.closes"), o.closes_at && moment(o.closes_at, o.timezone)], ["Published", o.published_on && day(o.published_on)], ["Place", [o.location, region, country].filter(Boolean).join(", ")], ["Value", value(o)], ["Kind", o.procurement_class && say(o.procurement_class)], ["Pay", o.details.pay && `${PAY[o.details.pay as keyof typeof PAY]}${o.details.pay_note ? `. ${o.details.pay_note}` : ""}`], ["Stage", o.details.stage && STAGE[o.details.stage as keyof typeof STAGE]], ["Sectors", o.sectors.map((s: Row) => s.name).join(", ")], ["Reference", o.source_reference ?? o.ref]]} />
      {o.poster && <div className="box"><h2 className="text-[1rem]">Posted by</h2><p className="mt-1 font-semibold">{o.poster.slug ? <Link className="link" href={`/companies/${o.poster.slug}`}>{o.poster.name}</Link> : o.poster.name}</p><p className="mt-2 flex flex-wrap gap-2"><Badge>{ORG_KIND[o.poster.kind as keyof typeof ORG_KIND]}</Badge>{o.poster.institution_status === "pending" ? <Badge tone="warn">Institution not confirmed</Badge> : <Level level={o.poster.verification_level} />}</p></div>}
      <div className="rounded-[10px] bg-mist p-4 text-[.95rem]"><h2 className="text-[1rem]">Where this came from</h2><p className="mt-1">{o.source_name}. {o.last_checked_at ? `Last checked ${day(o.last_checked_at)}.` : "Not checked by a person yet."} {o.attribution}</p>{o.known_gaps && <p className="mt-1 text-soft">{o.known_gaps}</p>}<div className="mt-3 flex flex-wrap gap-x-5 gap-y-2"><Report type="opportunity" id={o.id} /><Share title={o.title} /></div></div></aside></div>
  </article>;
}
