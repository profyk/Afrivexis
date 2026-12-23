"use client";
import Link from "@/components/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { opts } from "@afrivexis/shared";
import { SITE } from "@/lib/env";
import { Modal, useApp } from "./client";
import { Form } from "./form";
const REASON = { scam: "It looks like a scam", outdated: "It is out of date", inaccurate: "Something is wrong", abuse: "It is abusive", spam: "It is spam", copyright: "It uses my work", privacy: "It shows private information", other: "Something else" };
export function Report({ type, id, label }: { type: string; id: string; label?: string }) {
  const { api, signedIn, t } = useApp();
  const [open, set] = useState(false), path = usePathname();
  if (signedIn === false) return <Link className="link" href={`/sign-in?next=${encodeURIComponent(path)}`}>{label ?? t("act.report")}</Link>;
  return <><button type="button" className="link" onClick={() => set(true)}>{label ?? t("act.report")}</button><Modal open={open} onClose={() => set(false)} title="What is wrong?"><Form oneColumn fields={[{ name: "reason", label: "Reason", kind: "select", required: true, options: opts(REASON) }, { name: "details", label: "What did you see?", kind: "long" }]} submit="Send report" done="Thank you. A person will look at this." send={async (v) => { await api("/reports", { method: "POST", body: { ...v, target_type: type, target_id: id } }); set(false); }} /></Modal></>;
}
/** Most people here share by WhatsApp, so it comes first. The link carries nothing about who shared it. */
export function Share({ title, path }: { title: string; path?: string }) {
  const { say, t } = useApp(), here = usePathname(), url = SITE + (path ?? here);
  return <><a className="link" href={`https://wa.me/?text=${encodeURIComponent(`${title}\n${url}`)}`} target="_blank" rel="noopener noreferrer">{t("act.share")} (WhatsApp)</a><button type="button" className="link" onClick={async () => { try { await navigator.clipboard.writeText(url); say("Link copied."); } catch { say("Copy the address from the top of your browser.", true); } }}>Copy link</button></>;
}
