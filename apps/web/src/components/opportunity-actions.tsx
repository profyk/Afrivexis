"use client";
import Link, { useGo } from "@/components/link";
import { useState } from "react";
import type { Row } from "@afrivexis/shared";
import { Act, Modal, useApp, useLoad } from "./client";
import { Form } from "./form";
import { Note } from "./ui";

/** What a signed-in person can do with a listing. */
export function OpportunityActions({ o }: { o: Row }) {
  const { api, me, signedIn, meta, t } = useApp();
  const go = useGo();
  const saved = useLoad<Row[]>(me ? "/opportunities/saved" : null);
  const [org, setOrg] = useState(""), [applying, setApplying] = useState(false);
  if (signedIn === null) return <div className="skeleton h-11" />;
  if (!signedIn) return <p><Link className="btn btn-line w-full" href={`/sign-in?next=/opportunities/${o.id}`}>Sign in to save this</Link></p>;
  if (!me) return null;
  const mine = saved.data?.find((x) => x.id === o.id || x.opportunity_id === o.id);
  const teams = me.organisations.filter((x: Row) => x.permissions.includes("opps.team") || x.permissions.includes("bid.work"));
  const answer = ["trade", "procurement", "community_project"].includes(o.category) ? "Answer this post" : "Apply here";
  const current = org || teams[0]?.id;
  return <div className="space-y-4">
    {mine ? <Act className="btn btn-line w-full" run={async () => { await api(`/opportunities/${o.id}/save`, { method: "DELETE" }); saved.reload(); }}>{t("act.saved")}. Press to remove</Act> : <Act className="btn btn-line w-full" done="Saved. We will remind you before it closes." run={async () => { await api(`/opportunities/${o.id}/save`, { method: "PUT", body: {} }); saved.reload(); }}>{t("act.save")}</Act>}
    {o.accepts_applications && o.status !== "closed" && <><button type="button" className="btn btn-main w-full" onClick={() => setApplying(true)}>{answer}</button><Modal open={applying} onClose={() => setApplying(false)} title={answer}><Form oneColumn fields={[{ name: "message", label: "Your message", kind: "long", required: true, help: "Say who you are and why you fit." }, { name: "share_skills_profile", label: "Share my skills profile with this organisation", kind: "check" }]} submit="Send" done="Sent. We tell you when they answer." send={async (v) => { await api(`/opportunities/${o.id}/apply`, { method: "POST", body: v }); setApplying(false); }} /></Modal></>}
    {!!teams.length && <div className="border-t border-line pt-4"><p className="font-semibold">For your team</p>{teams.length > 1 && <select aria-label="Organisation" className="field mt-2" value={current} onChange={(e) => setOrg(e.target.value)}>{teams.map((x: Row) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>}
      <Match o={o.id} org={current} /><div className="mt-3 grid gap-2">{meta.features.bids && o.category === "procurement" && o.status !== "closed" && <Act className="btn btn-main" run={async () => { const b = await api(`/organisations/${current}/bids`, { method: "POST", body: { opportunity_id: o.id } }); go(`/orgs/${current}/bids/${b.id}`); }}>Start a bid</Act>}
        {meta.features.readiness && o.category === "procurement" && <Link className="btn btn-line" href={`/orgs/${current}/readiness?for=${o.id}`}>Check if we are ready</Link>}</div></div>}
  </div>;
}
function Match({ o, org }: { o: string; org: string }) {
  const m = useLoad(`/opportunities/${o}/match?org=${org}`);
  if (!m.data) return null;
  const list = (h: string, x: string[]) => !!x.length && <div><p className="font-medium">{h}</p><ul className="list-disc pl-5">{x.map((i) => <li key={i}>{i}</li>)}</ul></div>;
  return <details className="mt-3"><summary className="font-semibold text-blue">How it fits your profile: {m.data.score}%</summary><div className="mt-2 space-y-2 text-[.95rem]">{list("Fits", m.data.matched)}{list("Does not fit", m.data.missing)}{list("We cannot tell", m.data.unknown)}<Note>{m.data.note}</Note></div></details>;
}
