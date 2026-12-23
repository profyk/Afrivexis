"use client";
import { CARRY_BY, HOW_OFTEN, transportForm, type Row } from "@afrivexis/shared";
import { Crud, Head } from "@afrivexis/ui/area";
import { useLoad, View } from "@afrivexis/ui/client";
import Link from "@afrivexis/ui/link";
import { price } from "@afrivexis/ui/lists";
import { route } from "@afrivexis/ui/transport";
import { Badge, Note, Status } from "@afrivexis/ui/ui";
import type { OrgProps } from "./org";
import { PaperList, StepList, type Step } from "./papers";

const WHEN: Record<string, string> = { cross_border: "for routes that cross a border", dangerous_goods: "for dangerous goods" };
const BY: Record<string, string> = { road: "Trucks", rail: "Trains", both: "Trucks and trains" };
/** The whole way for a truck or train company: its services, then the papers the law asks for on exactly that work. */
export function Transport({ org, can }: OrgProps) {
  const path = `/organisations/${org}/transport`, l = useLoad(path);
  return <><Head title="Trucks and trains" intro="Advertise your routes to businesses that need goods moved. We confirm your legal papers first, and it is free."><Link className="btn btn-line" href="/transport/rules">Rules for carriers</Link></Head><View from={l}>{(d) => {
    const used: Row[] = d.needs.filter((n: Row) => n.used), ready = used.filter((n) => n.confirmed_until).length, titles = Object.fromEntries(d.needs.map((n: Row) => [n.code, n.title]));
    const live = d.services.filter((s: Row) => s.open && s.is_public).length, added = !!used.length, all = added && ready === used.length;
    const steps: Step[] = [
      ["Your services", added ? "Added. You can add more below." : "Add a route or service below. Then we show exactly which papers it needs.", added, null],
      ["Your papers", added ? `${ready} of ${used.length} confirmed.` : "We ask only for what the law asks for on your kind of work.", all, null],
      ["Company page", d.published ? "Your page is public." : "Clients open it from your advert, so publish it.", !!d.published, can("company.edit") ? `/orgs/${org}/company` : null],
    ];
    if (!d.needs.length) return <Note tone="warn" title="Not open in your country yet">We first read the transport rules of a country with a person who knows them. <Link className="link" href="/contact?topic=partnership">Tell us that you want this</Link></Note>;
    return <>{d.published && !!live && <div className="mb-6"><Note tone="good" title="Clients can find you">When somebody writes, you find it under <Link className="link" href={`/orgs/${org}/connections`}>Connections</Link>. <Link className="link" href="/transport">See the search</Link></Note></div>}
      <StepList steps={steps} />
      {d.can_edit && <Crud wide title="Services you advertise" items={d.services.map((s: Row) => ({ ...s, promise: !!s.promised_at }))} fields={transportForm} start={{ is_public: true, from_country: d.country_code, to_country: d.country_code, currency: "ZAR", goods: [], through: [] }} path={`${path}/services`} reload={l.reload} empty="Add your first route" add="Add a service"
        row={(s) => <><p className="flex flex-wrap items-center gap-2 font-semibold">{s.title}{!s.is_public ? <Badge>Hidden</Badge> : !s.open ? <Status value="needs_papers" /> : d.published ? <Badge tone="good">Public</Badge> : <Badge tone="warn">Publish your company page</Badge>}</p><p className="text-soft">{[CARRY_BY[s.mode as keyof typeof CARRY_BY], route(s), HOW_OFTEN[s.frequency as keyof typeof HOW_OFTEN], price(s)].join(" · ")}</p>{!!s.missing.length && <p className="mt-1">Still needed: {s.missing.map((c: string) => titles[c] ?? c).join(", ")}.</p>}</>} />}
      <PaperList needs={d.needs} org={org} page="transport" can={d.can_send} reload={l.reload} title="Papers for your services" others="Papers for other kinds of transport" about={(n) => `${BY[n.mode]}${WHEN[n.applies] ? `, ${WHEN[n.applies]}` : ""}`} />
      <p className="mt-8 max-w-[42rem] text-[.95rem] text-soft">Information, not legal advice. We name unions and agreements so that you know which rules hold. Do not write that a union supports your company unless you have its written permission.</p></>; }}</View></>;
}
