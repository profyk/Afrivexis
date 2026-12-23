"use client";
import { useState } from "react";
import { CARRY_BY, day, HOW_OFTEN, transportForm, type Field, type Row } from "@afrivexis/shared";
import { Crud, FormButton, Head } from "@afrivexis/ui/area";
import { useApp, useLoad, View } from "@afrivexis/ui/client";
import { FilePick } from "@afrivexis/ui/files";
import { Icon } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";
import { price } from "@afrivexis/ui/lists";
import { route } from "@afrivexis/ui/transport";
import { Badge, Note, Out, Status } from "@afrivexis/ui/ui";
import type { OrgProps } from "./org";

const WHEN: Record<string, string> = { cross_border: "for routes that cross a border", dangerous_goods: "for dangerous goods" };
const BY: Record<string, string> = { road: "Trucks", rail: "Trains", both: "Trucks and trains" };
/** The whole way for a truck or train company: its services, then the papers the law asks for on exactly that work. */
export function Transport({ org, can }: OrgProps) {
  const path = `/organisations/${org}/transport`, l = useLoad(path);
  return <><Head title="Trucks and trains" intro="Advertise your routes to businesses that need goods moved. We confirm your legal papers first, and it is free."><Link className="btn btn-line" href="/transport/rules">Rules for carriers</Link></Head><View from={l}>{(d) => {
    const used: Row[] = d.needs.filter((n: Row) => n.used), rest: Row[] = d.needs.filter((n: Row) => !n.used), ready = used.filter((n) => n.confirmed_until).length, titles = Object.fromEntries(d.needs.map((n: Row) => [n.code, n.title]));
    const live = d.services.filter((s: Row) => s.open && s.is_public).length, added = !!used.length, all = added && ready === used.length;
    const steps: [string, string, boolean, string | null][] = [
      ["Your services", added ? "Added. You can add more below." : "Add a route or service below. Then we show exactly which papers it needs.", added, null],
      ["Your papers", added ? `${ready} of ${used.length} confirmed.` : "We ask only for what the law asks for on your kind of work.", all, null],
      ["Company page", d.published ? "Your page is public." : "Clients open it from your advert, so publish it.", !!d.published, can("company.edit") ? `/orgs/${org}/company` : null],
    ];
    if (!d.needs.length) return <Note tone="warn" title="Not open in your country yet">We first read the transport rules of a country with a person who knows them. <Link className="link" href="/contact?topic=partnership">Tell us that you want this</Link></Note>;
    return <>{d.published && !!live && <div className="mb-6"><Note tone="good" title="Clients can find you">When somebody writes, you find it under <Link className="link" href={`/orgs/${org}/connections`}>Connections</Link>. <Link className="link" href="/transport">See the search</Link></Note></div>}
      <ol className="rows mb-10">{steps.map(([h, text, ok, to], i) => <li key={h} className="flex flex-wrap items-center gap-4 py-4"><span aria-hidden className={`font-head flex size-9 shrink-0 items-center justify-center rounded-full font-semibold ${ok ? "bg-goodbg text-good" : "bg-navy text-white"}`}>{ok ? <Icon name="checkmark-outline" className="size-5" /> : i + 1}</span><p className="min-w-0 flex-1 basis-60"><strong className="block">{h}{ok && <span className="sr-only">, done</span>}</strong>{text}</p>{!ok && to && <Link className="btn btn-line btn-small" href={to}>Open your page</Link>}</li>)}</ol>
      {d.can_edit && <Crud wide title="Services you advertise" items={d.services.map((s: Row) => ({ ...s, promise: !!s.promised_at }))} fields={transportForm} start={{ is_public: true, from_country: d.country_code, to_country: d.country_code, currency: "ZAR", goods: [], through: [] }} path={`${path}/services`} reload={l.reload} empty="Add your first route" add="Add a service"
        row={(s) => <><p className="flex flex-wrap items-center gap-2 font-semibold">{s.title}{!s.is_public ? <Badge>Hidden</Badge> : !s.open ? <Status value="needs_papers" /> : d.published ? <Badge tone="good">Public</Badge> : <Badge tone="warn">Publish your company page</Badge>}</p><p className="text-soft">{[CARRY_BY[s.mode as keyof typeof CARRY_BY], route(s), HOW_OFTEN[s.frequency as keyof typeof HOW_OFTEN], price(s)].join(" · ")}</p>{!!s.missing.length && <p className="mt-1">Still needed: {s.missing.map((c: string) => titles[c] ?? c).join(", ")}.</p>}</>} />}
      {added && <section className="mb-10"><h2>Papers for your services</h2><p className="mt-1 text-soft">Clients see that a paper is confirmed, and until when. Numbers, files and your words stay private.</p><ul className="rows mt-3">{used.map((n) => <Paper key={n.code} n={n} org={org} can={d.can_send} reload={l.reload} />)}</ul></section>}
      {!!rest.length && <details open={!added || undefined}><summary className="inline-block py-1.5 font-semibold text-blue">{added ? "Papers for other kinds of transport" : "Which papers will we ask for?"}</summary><ul className="rows mt-2">{rest.map((n) => <Paper key={n.code} n={n} org={org} can={d.can_send} reload={l.reload} />)}</ul></details>}
      <p className="mt-8 max-w-[42rem] text-[.95rem] text-soft">Information, not legal advice. We name unions and agreements so that you know which rules hold. Do not write that a union supports your company unless you have its written permission.</p></>; }}</View></>;
}
function Paper({ n, org, can, reload }: { n: Row; org: string; can: boolean; reload: () => void }) {
  const { api } = useApp(), [files, setFiles] = useState<string[]>([]), p: Row | null = n.paper, ended = p?.status === "confirmed" && p.expired;
  const fields: Field[] = [
    ...(n.may_not_apply ? [{ name: "not_ours", label: "This does not apply to us", kind: "check" as const, help: "Say why below. We check this too." }] : []),
    { name: "details", label: "Your answer", kind: "long", required: true, max: 2000, help: n.ask }, { name: "number", label: "Number on the paper", max: 200, when: (v) => !v.not_ours }, { name: "valid_until", label: "Valid until", kind: "date", when: (v) => !v.not_ours }];
  const start = p ? { not_ours: !p.applies, details: p.details, number: p.number, valid_until: p.status === "waiting" ? p.valid_until : null } : {};
  return <li className="flex flex-wrap items-start justify-between gap-3 py-4"><div className="min-w-0 flex-1 basis-72"><p className="flex flex-wrap items-center gap-2 font-semibold">{n.title}{n.confirmed_until && <Badge tone="good">Confirmed until {day(n.confirmed_until)}</Badge>}{n.waiting && <Status value="waiting" />}{p?.status === "refused" && <Status value="refused" />}{ended && !n.waiting && <Badge tone="bad">Expired</Badge>}{!n.confirmed_until && !n.waiting && !p && n.used && <Badge tone="warn">Needed</Badge>}</p>
    <p className="text-soft">{BY[n.mode]}{WHEN[n.applies] ? `, ${WHEN[n.applies]}` : ""}</p>{p?.note && p.status !== "waiting" && <p className="mt-1">Our note: {p.note}</p>}
    {n.law ? <details className="mt-1"><summary className="inline-block py-1 text-blue">Why we ask</summary><p className="mt-1 max-w-[42rem]">{n.law} <Out href={n.source_url}>Read the official source</Out></p></details> : <p className="mt-1 text-soft">We are reading this rule again.</p>}</div>
    {can && <FormButton label={n.waiting ? "Change what you sent" : p ? "Send a new one" : "Send this paper"} title={n.title} fields={fields} start={start} submit="Send for checking" done="Sent. A person looks at it and tells you." send={async ({ not_ours, ...v }) => { await api(`/organisations/${org}/transport/papers/${n.code}`, { method: "PUT", body: { ...v, applies: !not_ours, file_id: files[0] ?? (n.waiting ? p?.file_id : null) } }); setFiles([]); reload(); }}>{() => <FilePick org={org} purpose="verification" value={files} onChange={(x) => setFiles(x.slice(-1))} label="A copy of the paper, if you have one" />}</FormButton>}</li>;
}
