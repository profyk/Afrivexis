"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { opts } from "@afrivexis/shared";
import { Modal, useApp } from "./client";
import { Form } from "./form";
const REASON = { scam: "It looks like a scam", outdated: "It is out of date", inaccurate: "Something is wrong", abuse: "It is abusive", spam: "It is spam", copyright: "It uses my work", privacy: "It shows private information", other: "Something else" };
export function Report({ type, id, label }: { type: string; id: string; label?: string }) {
  const { api, signedIn, t } = useApp();
  const [open, set] = useState(false), path = usePathname();
  if (signedIn === false) return <Link className="link" href={`/sign-in?next=${encodeURIComponent(path)}`}>{label ?? t("act.report")}</Link>;
  return <><button type="button" className="link" onClick={() => set(true)}>{label ?? t("act.report")}</button><Modal open={open} onClose={() => set(false)} title="What is wrong?"><Form oneColumn fields={[{ name: "reason", label: "Reason", kind: "select", required: true, options: opts(REASON) }, { name: "details", label: "What did you see?", kind: "long" }]} submit="Send report" done="Thank you. A person will look at this." send={async (v) => { await api("/reports", { method: "POST", body: { ...v, target_type: type, target_id: id } }); set(false); }} /></Modal></>;
}
export function Share({ title }: { title: string }) {
  const { say, t } = useApp();
  return <button type="button" className="link" onClick={async () => { const url = location.href; try { if (navigator.share) await navigator.share({ title, url }); else { await navigator.clipboard.writeText(url); say("Link copied."); } } catch { /* closed by the person */ } }}>{t("act.share")}</button>;
}
