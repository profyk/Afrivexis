"use client";
import Link from "@afrivexis/ui/link";
import { useState, type FormEvent } from "react";
import { moment, type Row } from "@afrivexis/shared";
import { Act, useAct, useApp, useLoad, View } from "@afrivexis/ui/client";
import { Badge, Note } from "@afrivexis/ui/ui";
export function Assistant() {
  const { api, signedIn, meta } = useApp(), history = useLoad<Row[]>(signedIn ? "/assistant/history" : null), { act, busy } = useAct();
  const [q, setQ] = useState(""), [r, setR] = useState<Row | null>(null);
  if (signedIn === false) return <p><Link className="btn btn-main" href="/sign-in?next=/assistant">Sign in to ask a question</Link></p>;
  const ask = (e: FormEvent) => { e.preventDefault(); if (q.trim()) act(async () => setR(await api("/assistant/ask", { method: "POST", body: { question: q } }))); };
  return <div className="space-y-8"><form onSubmit={ask} className="space-y-3"><label htmlFor="ask" className="block font-semibold">Your question</label><textarea id="ask" className="field" rows={3} maxLength={1000} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Which grants are open to young farmers in Limpopo?" /><p className="text-[.925rem] text-soft">Do not type passwords, ID numbers or bank details.</p><button className="btn btn-main" disabled={busy}>{busy ? "Looking through our sources…" : "Ask"}</button></form>
    <div aria-live="polite">{r && <article className="space-y-4"><h2>Answer</h2>{r.message && <Note tone="info">{r.message}</Note>}{!!r.parts?.length && <p className="max-w-[42rem] whitespace-pre-line">{r.parts.map((p: Row, i: number) => <span key={i}>{p.text}{p.citations.map((c: Row) => c.index as number).map((n: number) => <a key={n} href={`#source-${n}`} className="link ml-0.5 align-super text-[.8rem]">[{n + 1}]</a>)}</span>)}</p>}
      {!!r.sources?.length && <section><h3>Sources</h3><ol className="rows mt-2">{r.sources.map((s: Row, i: number) => <li key={i} id={`source-${i}`} className="py-2.5">{i + 1}. <Link className="link" href={s.path}>{s.title}</Link> {s.cited && <Badge tone="info">Used</Badge>}</li>)}</ol></section>}
      <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4"><span>Did this help?</span>{[["helpful", "Yes"], ["wrong", "No, it is wrong"], ["outdated", "It is out of date"]].map(([k, l]) => <Act key={k} className="btn btn-line btn-small" done="Thank you." run={() => api(`/assistant/${r.id}/feedback`, { method: "POST", body: { feedback: k } })}>{l}</Act>)}</div></article>}</div>
    {!meta.assistant_writes_answers && <Note>The assistant currently lists matching sources from Afrivexis. It does not write answers yet.</Note>}
    {signedIn && <details><summary className="font-semibold text-blue">Your earlier questions</summary><View from={history}>{(l) => <ul className="rows mt-2">{l.map((x) => <li key={x.id} className="py-3"><p className="font-semibold">{x.question}</p><p className="whitespace-pre-line text-soft">{x.answer}</p><p className="text-[.875rem] text-soft">{moment(x.created_at)}</p></li>)}</ul>}</View></details>}</div>;
}
