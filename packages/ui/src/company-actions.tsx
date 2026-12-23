"use client";
import Link from "./link";
import { useState } from "react";
import type { Row } from "@afrivexis/shared";
import { Act, Modal, useApp } from "./client";
import { Form } from "./form";
/** Tells the merchant which video brought an enquiry. The server only counts it when the video is theirs. */
const watched = () => { try { const video = sessionStorage.getItem("video"); return video ? { video } : {}; } catch { return {}; } };
export function CompanyActions({ c }: { c: Row }) {
  const { api, me, signedIn } = useApp();
  const [open, set] = useState(false);
  if (signedIn === null) return <div className="skeleton h-11" />;
  if (!signedIn) return <Link className="btn btn-main w-full" href={`/sign-in?next=/companies/${c.slug}`}>Sign in to connect</Link>;
  const from = (me?.organisations ?? []).filter((o: Row) => o.id !== c.id && o.permissions.includes("network.request"));
  return <div className="grid gap-2">{from.length ? <button type="button" className="btn btn-main" onClick={() => set(true)}>Ask to connect</button> : <Link className="btn btn-main" href="/orgs/new">Open a merchant account to connect</Link>}<Act className="btn btn-line" done="You will hear about changes to this page." run={() => api(`/companies/${c.id}/follow`, { method: "PUT" })}>Follow</Act>
    <Modal open={open} onClose={() => set(false)} title={`Connect with ${c.name}`}><Form oneColumn start={{ from_org: from[0]?.id, kind: "connection" }} submit="Send request" done="Request sent. They choose whether to accept." fields={[{ name: "from_org", label: "On behalf of", kind: "select", required: true, options: from.map((o: Row) => ({ value: o.id, label: o.name })) }, { name: "purpose", label: "Why do you want to connect?", kind: "long", required: true, help: "A clear reason gets more answers." }]} send={async (v) => { await api("/connections", { method: "POST", body: { ...v, kind: "connection", to_org: c.id, ...watched() } }); set(false); }} /></Modal></div>;
}
