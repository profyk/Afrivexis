"use client";
import Link from "@afrivexis/ui/link";
import { CONDITION, day, importForm, type Row } from "@afrivexis/shared";
import { Crud, Head } from "@afrivexis/ui/area";
import { useApp, useLoad, View } from "@afrivexis/ui/client";
import { Icon } from "@afrivexis/ui/icon";
import { price } from "@afrivexis/ui/lists";
import { MediaButton } from "@afrivexis/ui/media";
import { Badge, Note, Status } from "@afrivexis/ui/ui";
import type { OrgProps } from "./org";

/** The whole way for a company outside Africa: four steps, then its products. Everything can be prepared while the check runs. */
export function Selling({ org, can }: OrgProps) {
  const { meta } = useApp(), path = `/organisations/${org}`, base = `/orgs/${org}`, l = useLoad(`${path}/selling`), c = useLoad(can("company.edit") ? `${path}/company` : null);
  const reload = () => { l.reload(); c.reload(); };
  return <><Head title="Sell to Africa" intro="African buyers see your products once these steps are done. You can prepare everything now." /><View from={l}>{(d) => {
    const busy = ["submitted", "in_review", "info_requested"].includes(d.check_status), done = d.products.filter((p: Row) => p.review_status === "approved").length;
    const steps: [string, string, boolean, string | null, string][] = [
      ["Company check", d.checked_until ? `Valid until ${day(d.checked_until)}. We check again every year.` : busy ? "We are working on it. Look there for questions from us." : "Ask for level 2. We confirm your registration, your address, the people in charge, and that nobody is under sanctions. It is free.", !!d.checked_until, `${base}/verification`, busy ? "See your request" : "Ask for the check"],
      ["Plan", d.products_allowed ? `Your plan has room for ${d.products_allowed} products.` : "Plans are not on sale yet. After your check, write to us and we start your plan. It never changes the result of the check.", !!d.products_allowed, "/contact?topic=partnership", "Write to us"],
      ["Company page", d.published ? "Your page is public." : "Fill it in, then publish it after the check and the plan.", d.published, `${base}/company`, "Open your page"],
      ["Products", done ? `${done} approved.` : "Add your products below, with pictures. A person looks at each one.", !!done, null, ""],
    ];
    return <>{!d.country_open && <div className="mb-6"><Note tone="bad" title="Selling from your country is paused">Buyers cannot see your products now. <Link className="link" href="/contact?topic=support">Ask us why</Link></Note></div>}{d.open && d.published && !!done && <div className="mb-6"><Note tone="good" title="African buyers can see you">When a buyer writes, you find it under <Link className="link" href={`${base}/connections`}>Connections</Link>.</Note></div>}
      <ol className="rows mb-10">{steps.map(([h, text, ok, to, act], i) => <li key={h} className="flex flex-wrap items-center gap-4 py-4"><span aria-hidden className={`font-head flex size-9 shrink-0 items-center justify-center rounded-full font-semibold ${ok ? "bg-goodbg text-good" : "bg-navy text-white"}`}>{ok ? <Icon name="checkmark-outline" className="size-5" /> : i + 1}</span><p className="min-w-0 flex-1 basis-60"><strong className="block">{h}{ok && <span className="sr-only">, done</span>}</strong>{text}</p>{!ok && to && <Link className="btn btn-line btn-small" href={to}>{act}</Link>}</li>)}</ol>
      {can("company.edit") && <View from={c}>{(x) => <Crud wide title="Products and machinery" intro="A change goes back to us for a quick look, and buyers see it again after that." items={x.offerings} fields={importForm} start={{ is_public: true, condition: "new", made_in: x.country_code, currency: "USD", delivers_to: [] }} path={`${path}/offerings`} reload={reload} empty="Add your first product" add="Add a product"
        row={(p) => <><p className="flex flex-wrap items-center gap-2 font-semibold">{p.name}{p.is_public ? <Status value={p.review_status} /> : <Badge>Hidden</Badge>}</p><p className="text-soft">{[price(p), CONDITION[p.condition as keyof typeof CONDITION], meta.sectors.find((s: Row) => s.id === p.sector_id)?.name].filter(Boolean).join(", ")}</p>{p.review_note && p.review_status === "refused" && <p className="mt-1">Our note: {p.review_note}</p>}</>} more={(p) => <MediaButton org={org} place="offering" id={p.id} name={p.name} />} />}</View>}</>; }}</View></>;
}
