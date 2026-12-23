"use client";
import { extractivesForm, offerLabels, type Row } from "@afrivexis/shared";
import { Crud, Head } from "@afrivexis/ui/area";
import { useLoad, View } from "@afrivexis/ui/client";
import { amount, handover, work } from "@afrivexis/ui/extractives";
import { Icon } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";
import { price } from "@afrivexis/ui/lists";
import { Badge, Note, Status } from "@afrivexis/ui/ui";
import type { OrgProps } from "./org";

/** The whole way for a mining, oil or gas company: its adverts, the papers for exactly that work, and a look by a person. */
export function Extractives({ org, can }: OrgProps) {
  const path = `/organisations/${org}/extractives`, l = useLoad(path);
  return <><Head title="Mining, oil and gas" intro="Advertise minerals, fuel, gas, equipment or services. We confirm your licence first, look at each advert, and it is free."><Link className="btn btn-line" href="/mining-oil-gas/rules">Rules and papers</Link></Head><View from={l}>{(d) => {
    const used: Row[] = d.needs.filter((n: Row) => n.used), rest: Row[] = d.needs.filter((n: Row) => !n.used), ready = used.filter((n) => n.confirmed_until).length, titles = Object.fromEntries(d.needs.map((n: Row) => [n.code, n.title]));
    const shown: Row[] = d.adverts.filter((a: Row) => a.is_public), looked = shown.filter((a) => a.review_status === "approved").length, live = shown.some((a) => a.open && a.review_status === "approved"), added = !!used.length, all = added && ready === used.length;
    const steps: [string, string, boolean, string | null][] = [
      ["Your work", added ? "Added. You can add more below." : "Add what you sell or do. Then we show exactly which papers it needs.", added, null],
      ["Your licence and papers", added ? `${ready} of ${used.length} confirmed.` : "We ask only for what the law asks for on your kind of work.", all, null],
      ["Our look at your advert", looked ? `${looked} of ${shown.length} looked at.` : "A person reads each advert once the papers are confirmed.", !!shown.length && looked === shown.length, null],
      ["Company page", d.published ? "Your page is public." : "Buyers open it from your advert, so publish it.", !!d.published, can("company.edit") ? `/orgs/${org}/company` : null],
    ];
    if (!d.needs.length) return <Note tone="warn" title="Not open in your country yet">We first read the mining and fuel laws of a country with a person who knows them. <Link className="link" href="/contact?topic=partnership">Tell us that you want this</Link></Note>;
    return <>{d.published && live && <div className="mb-6"><Note tone="good" title="Buyers can find you">When somebody writes, you find it under <Link className="link" href={`/orgs/${org}/connections`}>Connections</Link>. <Link className="link" href="/mining-oil-gas">See the search</Link></Note></div>}
      <ol className="rows mb-10">{steps.map(([h, text, ok, to], i) => <li key={h} className="flex flex-wrap items-center gap-4 py-4"><span aria-hidden className={`font-head flex size-9 shrink-0 items-center justify-center rounded-full font-semibold ${ok ? "bg-goodbg text-good" : "bg-navy text-white"}`}>{ok ? <Icon name="checkmark-outline" className="size-5" /> : i + 1}</span><p className="min-w-0 flex-1 basis-60"><strong className="block">{h}{ok && <span className="sr-only">, done</span>}</strong>{text}</p>{!ok && to && <Link className="btn btn-line btn-small" href={to}>Open your page</Link>}</li>)}</ol>
      {d.can_edit && <Crud wide title="What you advertise" items={d.adverts.map((a: Row) => ({ ...a, promise: !!a.promised_at }))} fields={extractivesForm} start={{ is_public: true, country_code: d.country_code, currency: "ZAR", offers: [] }} path={`${path}/adverts`} reload={l.reload} empty="Add your first advert" add="Add an advert"
        row={(a) => <><p className="flex flex-wrap items-center gap-2 font-semibold">{a.title}<State a={a} published={d.published} /></p><p className="text-soft">{[work(a), offerLabels(a.activity, a.offers), a.place, amount(a), handover(a), price(a)].filter(Boolean).join(" · ")}</p>{!!a.missing.length && <p className="mt-1">Still needed: {a.missing.map((c: string) => titles[c] ?? c).join(", ")}.</p>}{a.review_status === "refused" && <p className="mt-1">Our note: {a.review_note} Change the advert, and we look again.</p>}</>} />}
      <PaperLists />
      <p className="mt-8 max-w-[42rem] text-[.95rem] text-soft">Information, not legal advice. If you change the words, the goods or the place of an advert, a person looks at it again first. You can change the price and the amount at any time.</p></>; }}</View></>;
}
function State({ a, published }: { a: Row; published: boolean }) {
  if (!a.is_public) return <Badge>Hidden</Badge>;
  if (a.review_status === "refused") return <Status value="refused" />;
  if (!a.open) return <Status value="needs_papers" />;
  if (a.review_status === "waiting") return <Status value="waiting" />;
  return published ? <Badge tone="good">Public</Badge> : <Badge tone="warn">Publish your company page</Badge>;
}
