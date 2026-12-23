"use client";
import { useState } from "react";
import { CONDITION, day, DELIVERY_TERMS, type Row } from "@afrivexis/shared";
import { FormButton, Head } from "@afrivexis/ui/area";
import { useLoad, View } from "@afrivexis/ui/client";
import { Abroad, Level, price } from "@afrivexis/ui/lists";
import { Gallery } from "@afrivexis/ui/media";
import { Badge, Empty, Facts, Note, Out } from "@afrivexis/ui/ui";
import { Decide, Tabs, useSend } from "./admin";

const checks = [{ name: "looked", label: "I read everything and looked at every picture", kind: "check" as const }, { name: "allowed", label: "It may be sold, and it is not a copy of somebody else’s brand", kind: "check" as const }];
const name = new Intl.DisplayNames(["en"], { type: "region" });
/** Every product from a seller outside Africa, before buyers see it and after each change. */
export function Products() {
  const [tab, set] = useState("waiting"), l = useLoad<Row[]>(`/desk/products?status=${tab}`), send = useSend(l.reload);
  return <><Head title="Products from abroad" intro="Look for weapons, drugs, copies of brands, hazardous waste, wildlife and prices that are too good to be true. When you are not sure, send it back and ask." /><Tabs label="Show" value={tab} set={set} items={{ waiting: "To look at", approved: "Approved", refused: "Sent back" }} />
    <View from={l}>{(d) => d.length ? <ul className="space-y-6">{d.map((p) => <li key={p.id} className="box"><div className="flex flex-wrap items-center gap-2"><Abroad from={p.country_code} /><Level level={p.verification_level} />{!p.open && <Badge tone="warn">Not public yet: check or plan missing</Badge>}{p.condition !== "new" && <Badge tone="warn">{CONDITION[p.condition as keyof typeof CONDITION]}</Badge>}</div>
      <h2 className="mt-2">{p.name}</h2><p className="text-soft">{p.company}, changed {day(p.updated_at)}. <Out href={p.official_url}>Company website</Out></p>{!!p.warnings.length && <div className="mt-3"><Note tone="warn" title="Signs of a scam"><ul className="list-disc pl-5">{p.warnings.map((w: Row) => <li key={w.code}>{w.advice}</li>)}</ul></Note></div>}<p className="my-3 max-w-3xl whitespace-pre-line">{p.description}</p>
      <Facts items={[["Price", price(p)], ["Sector", p.sector], ["Kind", p.category], ["Made in", p.made_in && name.of(p.made_in)], ["Delivers to", p.delivers_to.map((c: string) => name.of(c)).join(", ")], ["The price covers", DELIVERY_TERMS[p.delivery_terms as keyof typeof DELIVERY_TERMS]], ["HS code", p.hs_code], ["Smallest order", p.minimum_order], ["Warranty", p.warranty], ["Parts and repairs", p.after_sales]]} /><div className="mt-4">{p.media.length ? <Gallery media={p.media} /> : <p className="text-soft">No pictures yet.</p>}</div>{p.review_note && <div className="mt-4"><Note title="Last note">{p.review_note}</Note></div>}
      {tab !== "refused" && <div className="mt-5 flex flex-wrap gap-2">{tab === "approved" ? <FormButton className="btn btn-bad btn-small" label="Take it down" fields={[{ name: "note", label: "Tell the seller why", kind: "long", required: true }]} send={(v) => send("POST", `/desk/products/${p.id}`, { ...v, approve: false, version: p.updated_at })} /> : <Decide extra={checks} send={(approve, v) => send("POST", `/desk/products/${p.id}`, { ...v, approve, version: p.updated_at })} />}</div>}</li>)}</ul> : <Empty title="Nothing here" />}</View></>;
}
