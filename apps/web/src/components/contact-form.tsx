"use client";
import { useState } from "react";
import { opts } from "@afrivexis/shared";
import { useApp } from "@afrivexis/ui/client";
import { Form } from "@afrivexis/ui/form";
import { Note } from "@afrivexis/ui/ui";
export function ContactForm({ topic }: { topic: string }) {
  const { api, me } = useApp();
  const [ref, setRef] = useState("");
  if (ref) return <Note tone="good" title="We have your message">Your reference is {ref}. We will answer by email.</Note>;
  return <Form key={me?.id ?? "guest"} start={{ topic, name: me?.display_name, email: me?.email }} submit="Send message" send={async (v, all) => { const r = await api("/site/contact", { method: "POST", body: { ...v, website: all.website ?? "" } }); setRef(r.ref ?? "saved"); }}
    fields={[{ name: "topic", label: "What is it about?", kind: "select", required: true, options: opts({ general: "A question", support: "Help with my account", report: "Report a scam or a problem", partnership: "Working together", privacy: "My personal information", paia: "Request for information (PAIA)", press: "Press" }) }, { name: "name", label: "Your name", required: true }, { name: "email", label: "Your email", kind: "email", required: true }, { name: "message", label: "Your message", kind: "long", required: true }]}>
    {(v, set) => <div className="absolute -left-[9999px]" aria-hidden><label>Leave this empty<input tabIndex={-1} autoComplete="off" value={v.website ?? ""} onChange={(e) => set("website", e.target.value)} /></label></div>}</Form>;
}
