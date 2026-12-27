"use client";
import Link from "./link";
import { useState } from "react";
import type { Row } from "@afrivexis/shared";
import { Modal, useApp } from "./client";
import { FollowButton } from "./feed";
import { Form } from "./form";
import { Note } from "./ui";
/** Tells the merchant which video brought an enquiry. The server only counts it when the video is theirs. */
const watched = () => { try { const video = sessionStorage.getItem("video"); return video ? { video } : {}; } catch { return {}; } };
type About = { id: string; name: string };
/** `product`, `transport`, `produce` or `extractive` fills in the first message, so the company knows what the buyer looked at. */
export function CompanyActions({ c, product, transport, produce, extractive }: { c: Row; product?: About; transport?: About; produce?: About; extractive?: About & { goods: boolean } }) {
  const { api, me, signedIn } = useApp();
  const [open, set] = useState(false), about = product ?? transport ?? produce ?? extractive, who = transport ? "company" : produce ? "farmer" : "seller";
  if (signedIn === null) return <div className="skeleton h-11" />;
  if (!signedIn) return <Link className="btn btn-main w-full" href={`/sign-in?next=${product ? `/products/${product.id}` : transport ? `/transport/${transport.id}` : extractive ? `/mining-oil-gas/${extractive.id}` : produce ? `/farmers/${produce.id}` : `/companies/${c.slug}`}`}>{about ? `Sign in to ask the ${who}` : "Sign in to connect"}</Link>;
  const from = (me?.organisations ?? []).filter((o: Row) => o.id !== c.id && !o.international && o.permissions.includes("network.request"));
  // To write first to another African country, a business must be checked. The server decides. This only says it before someone writes a long message.
  const may = (o: Row) => !c.country_code || c.international || o.country_code === c.country_code || o.verification_level >= (o.kind === "registered" ? 2 : 1), ready = from.filter(may);
  return <div className="grid gap-2">{from.length ? <button type="button" className="btn btn-main" onClick={() => set(true)}>{about ? `Ask the ${who}` : "Ask to connect"}</button> : <Link className="btn btn-main" href="/orgs/new">{me?.organisations.some((o: Row) => o.id === c.id) ? "This is your own page" : about ? "Open a merchant account to ask" : "Open a merchant account to connect"}</Link>}<FollowButton org={c.id} name={c.name} />
    <Modal open={open} onClose={() => set(false)} title={`Connect with ${c.name}`}>{!ready.length && from[0] ? <Note title="Get your business checked first"><p>To write first to a business in another country, yours must be checked. It is free, and it protects both sides. You can always answer businesses that write to you.</p><Link className="btn btn-main mt-3" href={`/orgs/${from[0].id}/verification`}>Get checked</Link></Note> : <Form oneColumn start={{ from_org: ready[0]?.id, kind: "connection", purpose: product ? `We are interested in: ${product.name}\n\nHow many we need: \nDeliver to: ` : transport ? `We are interested in: ${transport.name}\n\nWhat the goods are, and how heavy: \nWhere they are, and when: \nWhere they must go: ` : extractive ? `We are interested in: ${extractive.name}\n\n${extractive.goods ? "How much we need, and how often: \nQuality we need: \nWhere it must go: " : "What needs to be done, and where: \nWhen it must start: "}` : produce ? `We want to buy: ${produce.name}\n\nHow much, and how often: \nWhen we need it: \nCollect, or deliver to: ` : undefined }} submit="Send request" done="Request sent. They choose whether to accept." fields={[{ name: "from_org", label: "On behalf of", kind: "select", required: true, options: ready.map((o: Row) => ({ value: o.id, label: o.name })) }, { name: "purpose", label: about ? "Your question" : "Why do you want to connect?", kind: "long", required: true, help: transport ? "Always say when goods are dangerous. The company must know before they arrive." : extractive ? "Ask for the test report or licence number again. Never pay before you have checked both." : produce ? "Say how much you need, when and where. Agree on quality and price before anyone travels." : product ? "Say how many you need and where. Ask for the full cost to your door." : "A clear reason gets more answers." }]} send={async (v) => { await api("/connections", { method: "POST", body: { ...v, kind: "connection", to_org: c.id, ...watched() } }); set(false); }} />}</Modal></div>;
}
