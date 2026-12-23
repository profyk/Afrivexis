"use client";
import { day, PRODUCE, produceForm, type Row } from "@afrivexis/shared";
import { Crud, FormButton, Head } from "@afrivexis/ui/area";
import { Act, useApp, useLoad, View } from "@afrivexis/ui/client";
import { amount, FarmRule, whereabouts } from "@afrivexis/ui/farming";
import Link from "@afrivexis/ui/link";
import { price } from "@afrivexis/ui/lists";
import { MediaButton } from "@afrivexis/ui/media";
import { Badge, Closing, Note, Status } from "@afrivexis/ui/ui";
import type { OrgProps } from "./org";
import { PaperList, StepList, type Step } from "./papers";

const kinds = (n: Row) => n.produce.map((k: string) => PRODUCE[k as keyof typeof PRODUCE] ?? k).join(", ");
/** Everything a farmer needs in one place: what is for sale now, who is buying, the papers for animals and prepared food, and where to find help. */
export function Farming({ org, can }: OrgProps) {
  const { meta } = useApp(), path = `/organisations/${org}/farming`, l = useLoad(path), today = new Date().toISOString().slice(0, 10);
  return <><Head title="Harvests and animals" intro="Say what is ready, how much and where. Buyers ask you directly, and it is free."><Link className="btn btn-line" href="/farmers/rules">Rules for farmers</Link></Head><View from={l}>{(d) => {
    const used: Row[] = d.needs.filter((n: Row) => n.used), sure = used.filter((n) => n.confirmed_until).length, titles = Object.fromEntries(d.needs.map((n: Row) => [n.code, n.title])), live = d.produce.filter((f: Row) => f.live).length;
    const steps: Step[] = [
      ["What you sell", d.produce.length ? "Added. You can add more below." : "Add your first harvest below. It takes about two minutes.", !!d.produce.length, null],
      ...(used.length ? [["Your papers", `${sure} of ${used.length} confirmed. Crops, eggs, live birds and honey do not wait for this.`, sure === used.length, null] as Step] : []),
      ["Your page", d.published ? "Your page is public." : "Two short answers. Your harvest shows once buyers can read who you are.", !!d.published, d.page && <ShowFarm org={org} page={d.page} reload={l.reload} />],
    ];
    if (!d.needs.length) return <Note tone="warn" title="Not open in your country yet">We first read the farming rules of a country with a person who knows them. <Link className="link" href="/contact?topic=partnership">Tell us that you want this</Link></Note>;
    return <>{live ? <div className="mb-6"><Note tone="good" title={live === 1 ? "Buyers can see 1 harvest" : `Buyers can see ${live} harvests`}>When somebody writes, you find it under <Link className="link" href={`/orgs/${org}/connections`}>Connections</Link>. <Link className="link" href="/farmers">See the search</Link></Note></div> : <StepList steps={steps} />}
      {!d.can_edit ? <Note title="Your role does not include this list">Ask an Owner to change your role.</Note> : <Crud wide title="What you sell" items={d.produce.map((f: Row) => ({ ...f, promise: !!f.promised_at }))} fields={produceForm} start={{ is_public: true, available_from: today, currency: "ZAR", how_often: "once", exports_to: [] }} path={`${path}/produce`} reload={l.reload} empty="Add your first harvest" add="Add a harvest"
        row={(f) => <><p className="flex flex-wrap items-center gap-2 font-semibold">{f.live ? <Link className="hover:underline" href={`/farmers/${f.id}`}>{f.name}</Link> : f.name}{!f.is_public ? <Badge>Hidden</Badge> : f.sold_out ? <Status value="sold_out" /> : f.past ? <Badge tone="warn">The last day has passed</Badge> : !f.open ? <Status value="needs_papers" /> : f.ask_health ? <Status value="needs_health" /> : d.published ? <Badge tone="good">Public</Badge> : <Badge tone="warn">Show your farm first</Badge>}</p>
          <p className="text-soft">{[amount(f), `${day(f.available_from)} to ${day(f.available_until)}`, whereabouts(f), price(f)].join(" · ")}</p>{!!f.missing.length && <p className="mt-1">Still needed: {f.missing.map((c: string) => titles[c] ?? c).join(", ")}.</p>}</>}
        more={(f) => <Quick f={f} org={org} path={`${path}/produce/${f.id}`} reload={l.reload} />} />}
      {!!d.buyers.length && <section className="mb-10"><h2>Who is buying now</h2><p className="mt-1 text-soft">Open requests for farm products. Answer before they close.</p><ul className="rows mt-2">{d.buyers.map((b: Row) => <li key={b.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><span><Link className="font-semibold hover:underline" href={b.kind === "rfq" ? `/rfqs/${b.id}` : `/opportunities/${b.id}`}>{b.title}</Link>{b.place && <span className="block text-soft">Deliver to {b.place}</span>}</span>{b.closes_at && <Closing at={b.closes_at} />}</li>)}</ul></section>}
      <PaperList needs={d.needs} org={org} page="farming" can={d.can_send} reload={l.reload} title="Papers for what you sell" others="Papers for other farm products" about={kinds} />
      <section className="mt-10"><h2>Sell, move and get paid</h2><ul className="mt-3 flex flex-wrap gap-2">{meta.features.transport && <li><Link className="btn btn-line" href="/transport">Find a truck</Link></li>}{meta.features.client_invoices && can("sales.manage") && <li><Link className="btn btn-line" href={`/orgs/${org}/sales/new`}>Send the buyer an invoice</Link></li>}<li><Link className="btn btn-line" href="/trade">Sell to another African country</Link></li></ul></section>
      {!!d.help.length && <section className="mt-10"><h2>Help for farmers</h2><ul className="rows mt-2">{d.help.map((r: Row) => <FarmRule key={r.code} r={r} />)}</ul></section>}
      <p className="mt-8 max-w-[42rem] text-[.95rem] text-soft">Information, not legal advice. Afrivexis never takes the money for a sale, and never asks you to pay so that a buyer can be found.</p></>; }}</View></>;
}
/** Makes the farm's page public from two short answers, so nobody has to fill in the whole company page first. */
function ShowFarm({ org, page, reload }: { org: string; page: Row; reload: () => void }) {
  const { api, meta } = useApp(), farm = meta.sectors.find((s: Row) => s.code === "agriculture")?.id;
  return <FormButton className="btn btn-main btn-small" label="Show my farm" fields={[{ name: "tagline", label: "Your farm in one line", required: true, max: 160, placeholder: "Fresh vegetables every week near Tzaneen" }, { name: "description", label: "About you and your farm", kind: "long", required: true, max: 2000, help: "Who you are and what you grow. Leave out where the farm is, and your phone number." }]} start={{ tagline: page.tagline, description: page.description }} submit="Show it to buyers" done="Your farm page is public."
    send={async (v) => { await api(`/organisations/${org}/company`, { method: "PATCH", body: { ...v, ...(page.in_a_sector || !farm ? {} : { sectors: [farm] }) } }); await api(`/organisations/${org}/company/publish`, { method: "POST", body: { published: true } }); reload(); }} />;
}
/** The changes a farmer makes most, each with one tap. */
function Quick({ f, org, path, reload }: { f: Row; org: string; path: string; reload: () => void }) {
  const { api } = useApp(), set = async (body: Row) => { await api(path, { method: "PATCH", body }); reload(); }, name = <span className="sr-only">: {f.name}</span>;
  return <div className="flex basis-full flex-wrap gap-2">
    {f.ask_health && <Act className="btn btn-main btn-small" done="Thank you. Buyers can see them again." confirm={{ title: "Are the animals healthy?", text: "No animal is limping or has blisters, and no quarantine or movement stop holds for your farm.", yes: "Yes, they are healthy" }} run={() => set({ healthy: true })}>The animals are healthy{name}</Act>}
    {!f.past && <><Act className="btn btn-line btn-small" done={f.sold_out ? "Buyers see it again within a minute." : "Within a minute, buyers no longer see it."} run={() => set({ sold_out: !f.sold_out })}>{f.sold_out ? "I have more" : "Sold out"}{name}</Act>{!f.sold_out && <FormButton label="Change how much is left" title={`How much is left? ${f.name}`} fields={[{ name: "quantity", label: "How much is left", kind: "number", required: true }]} start={{ quantity: String(f.quantity) }} done="Saved." send={(v) => set(v)} />}</>}
    <MediaButton org={org} place="produce" id={f.id} name={f.name} /></div>;
}
