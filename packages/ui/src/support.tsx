"use client";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, moment, type Row } from "@afrivexis/shared";
import { Text } from "./auth";
import { useAct, useApp, useLoad, View } from "./client";
import { CONNECTED } from "./lib/env";
import Link from "./link";
import { Badge, Note } from "./ui";

/** Visitors without an account keep the key to their own conversation in this browser. */
type Held = { id: string; key: string; ref: string; at: number };
const STORE = "help", held = (): Held[] => { try { return (JSON.parse(localStorage.getItem(STORE) ?? "[]") as Held[]).filter((h) => h.at > Date.now() - 60 * 86_400_000); } catch { return []; } };
const hold = (h: Held) => { try { localStorage.setItem(STORE, JSON.stringify([h, ...held().filter((x) => x.id !== h.id)].slice(0, 5))); } catch { /* private browsing: the email has the link too */ } };
const DAY = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], STATE: Record<string, string> = { open: "With our team", waiting: "Your turn", solved: "Solved", closed: "Closed" };
const span = (d: number[]) => d.length > 2 && d.every((x, i) => !i || x === d[i - 1] + 1) ? `${DAY[d[0]]} to ${DAY[d.at(-1)!]}` : d.map((x) => DAY[x]).join(", ");
const when = (h: Row) => `${span(h.days)}, ${h.opens} to ${h.closes} (${h.timezone.split("/").pop().replace("_", " ")} time)`;

/** The help button in the corner of the website and the merchant portal. It loads nothing until someone opens it. */
export function HelpChat() {
  const { me } = useApp(), path = usePathname(), [open, setOpen] = useState(false), [ticket, setTicket] = useState<string | null>(null), box = useRef<HTMLDivElement>(null), button = useRef<HTMLButtonElement>(null);
  const info = useLoad(me && !open ? "/support/info" : null), unread = info.data?.unread ?? 0;
  useEffect(() => { if (!open) return; box.current?.focus(); const f = (e: KeyboardEvent) => { if (e.key === "Escape" && !document.querySelector("dialog[open]")) { setOpen(false); button.current?.focus(); } }; addEventListener("keydown", f); return () => removeEventListener("keydown", f); }, [open]);
  if (!CONNECTED || /^\/(support|sign-in|sign-up|recover|reset-password|welcome)(\/|$)/.test(path)) return null;
  return <div className="no-print">{open && <div ref={box} tabIndex={-1} role="dialog" aria-label="Help chat" className="fixed inset-x-2 bottom-2 z-50 flex max-h-[min(40rem,calc(100dvh-1rem))] flex-col overflow-hidden rounded-[16px] border border-line bg-surface shadow-2xl outline-none sm:inset-x-auto sm:bottom-5 sm:right-5 sm:w-[24rem]"><Panel ticket={ticket} setTicket={setTicket} close={() => { setOpen(false); button.current?.focus(); }} /></div>}
    {!open && <button ref={button} type="button" onClick={() => setOpen(true)} className="fixed bottom-4 right-4 z-40 flex items-center gap-2 rounded-full border border-white/25 bg-navy px-4 py-3 font-semibold text-white shadow-lg hover:bg-press"><Bubble />Help{!!unread && <span className="rounded-full bg-gold px-2 text-[.875rem] text-on-gold">{unread}<span className="sr-only"> new answers</span></span>}</button>}</div>;
}
const Bubble = () => <svg aria-hidden="true" viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round"><path d="M4 5h16v11H9l-5 4z" /></svg>;
/** The same chat as a page, for the link in an email and for small screens. */
export function HelpPage({ id }: { id?: string }) {
  const [ticket, setTicket] = useState<string | null>(id ?? null), [ready, setReady] = useState(!id);
  // The key stands behind the # in the email link, so it never reaches a server log. It moves to this browser, and leaves the address bar.
  useEffect(() => { if (!id) return; const key = new URLSearchParams(location.hash.slice(1)).get("key"); if (key) { hold({ id, key, ref: "", at: Date.now() }); history.replaceState(null, "", location.pathname); } const t = setTimeout(() => setReady(true), 0); return () => clearTimeout(t); }, [id]);
  return <div className="wrap max-w-2xl py-8"><h1 className="mb-5">{id ? "Your question" : "Talk to us"}</h1><div className="flex max-h-[max(36rem,calc(100dvh-13rem))] min-h-[30rem] flex-col overflow-hidden rounded-[16px] border border-line bg-surface">{ready && <Panel ticket={ticket} setTicket={setTicket} page />}</div></div>;
}
function Panel({ ticket, setTicket, close, page }: { ticket: string | null; setTicket: (id: string | null) => void; close?: () => void; page?: boolean }) {
  const l = useLoad("/support/info");
  return <><div className="on-navy flex items-center gap-3 bg-navy px-4 py-3 text-white"><img src="/brand/mark-dark.webp" alt="" width={43} height={26} className="skip-low h-[26px] w-auto" /><div className="min-w-0 flex-1"><p className="font-head font-semibold">{l.data?.team ?? "Afrivexis Support"}</p>{l.data && <p className="flex items-center gap-1.5 text-[.875rem] text-[#d5def0]"><span aria-hidden="true" className={`size-2 rounded-full ${l.data.open ? "bg-[#5fd39b]" : "bg-[#aab7d4]"}`} />{l.data.open ? "We are here now" : "Closed now, we answer later"}</p>}</div>{ticket && <button type="button" className="rounded px-2 py-1 underline" onClick={() => setTicket(null)}>New<span className="sr-only"> question</span></button>}{close && <button type="button" className="rounded px-2 py-1 underline" onClick={close}>Close</button>}</div><div aria-hidden="true" className="weave shrink-0" />
    {ticket ? <Talk key={ticket} id={ticket} page={page} /> : <div className="overflow-y-auto p-4"><View from={l} rows={3}>{(i) => <Start i={i} open={setTicket} />}</View></div>}</>;
}
function Start({ i, open }: { i: Row; open: (id: string) => void }) {
  const { api, me, signedIn, place } = useApp(), { act, busy } = useAct(), mine = useLoad(signedIn ? "/support/tickets?size=5" : null), [guest] = useState(() => typeof localStorage === "undefined" ? [] : held()), org = me?.organisations?.[0]?.id;
  const send = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>; void act(async () => { const r = await api("/support/tickets", { method: "POST", body: { category: f.category, message: f.message, website: f.website, place, ...(me ? { organisation_id: place === "portal" ? org : undefined } : { name: f.name, email: f.email }) } }); if (!r.id) return; if (r.key) hold({ id: r.id, key: r.key, ref: r.ref, at: Date.now() }); open(r.id); }); };
  const earlier: Row[] = signedIn ? mine.data?.items ?? [] : guest;
  return <><p className="whitespace-pre-line">{i.open ? i.welcome : i.away}</p><p className="mt-1 text-[.925rem] text-soft">{when(i.hours)}</p>
    {!!earlier.length && <section className="mt-4"><h2 className="!text-[1rem]">Your questions</h2><ul className="rows mt-1">{earlier.map((x) => <li key={x.id}><button type="button" className="flex w-full items-center justify-between gap-3 py-2.5 text-left hover:underline" onClick={() => open(x.id)}><span className="min-w-0 truncate">{x.subject ?? (x.ref ? `Question ${x.ref}` : "Your question")}</span>{x.unread ? <Badge tone="gold">New answer</Badge> : x.status && <span className="shrink-0 text-[.925rem] text-soft">{STATE[x.status]}</span>}</button></li>)}</ul></section>}
    <form onSubmit={send} className="mt-4 space-y-4 border-t border-line pt-4">{!me && <><Text name="name" id="help-name" label="Your name" autoComplete="name" required maxLength={120} /><Text name="email" id="help-email" type="email" label="Your email" autoComplete="email" required help="We also send the answer there." /></>}
      <div className="space-y-1.5"><label className="block font-semibold" htmlFor="help-kind">What is it about?</label><select id="help-kind" name="category" className="field" required defaultValue=""><option value="" disabled>Choose one</option>{i.categories.map((c: Row) => <option key={c.value} value={c.value}>{c.label}</option>)}</select></div>
      <div className="space-y-1.5"><label className="block font-semibold" htmlFor="help-text">Your question</label><textarea id="help-text" name="message" className="field" rows={4} required maxLength={5000} /></div>
      <div className="hidden" aria-hidden="true"><label>Website<input name="website" tabIndex={-1} autoComplete="off" /></label></div>
      <button className="btn btn-main w-full" disabled={busy || signedIn === null}>{busy ? "Sending…" : "Send"}</button><p className="text-[.925rem] text-soft">Never send a password, PIN or bank details. <Link className="link" href="/legal/privacy">How we use what you write</Link></p></form></>;
}
function Talk({ id, page }: { id: string; page?: boolean }) {
  const { api, signedIn } = useApp(), { act, busy } = useAct(), [t, setT] = useState<Row | null>(null), [list, setList] = useState<Row[]>([]), [problem, setProblem] = useState<string | null>(null), [text, setText] = useState(""), end = useRef<HTMLDivElement>(null), seen = useRef(0);
  const [headers] = useState<Record<string, string>>(() => { const k = held().find((h) => h.id === id)?.key; return k ? { "x-support-key": k } : {} as Record<string, string>; });
  // Only new messages are asked for, so an open chat costs little data.
  const fresh = useCallback(async () => {
    try { const r = await api(`/support/tickets/${id}?after=${seen.current}`, { headers }), more = (r.messages as Row[]).filter((m) => m.id > seen.current); if (more.length) { seen.current = more.at(-1)!.id; setList((old) => [...old, ...more]); } setT(r); setProblem(null); }
    catch (e) { if (e instanceof ApiError && e.status === 404) setProblem("missing"); else if (!seen.current) setProblem(e instanceof Error ? e.message : ""); }
  }, [api, id, headers]);
  useEffect(() => { if (signedIn === null) return; const first = setTimeout(fresh, 0), timer = setInterval(() => { if (document.visibilityState === "visible") void fresh(); }, 5000); return () => { clearTimeout(first); clearInterval(timer); }; }, [fresh, signedIn]);
  useEffect(() => { if (end.current) end.current.scrollTop = end.current.scrollHeight; }, [list.length, t?.status]);
  const post = (path: string, body?: Row) => api(`/support/tickets/${id}/${path}`, { method: "POST", body, headers });
  if (problem === "missing") return <div className="p-4"><Note tone="warn" title="We can’t open this conversation here">{signedIn ? "It belongs to another account." : <>If you have an account, <Link className="link" href={`/sign-in?next=/support/${id}`}>sign in</Link>. If not, use the newest link we emailed you.</>}</Note></div>;
  if (problem) return <div className="p-4"><Note tone="bad">{problem}</Note></div>;
  if (!t) return <div className="p-4"><div className="skeleton h-40" /></div>;
  const over = t.status === "closed", done = over || t.status === "solved";
  return <><div ref={end} tabIndex={0} role="group" aria-label="Messages" className={`grow space-y-3 overflow-y-auto p-4 ${page ? "min-h-80" : ""}`}><p className="text-[.925rem] text-soft"><span className="block font-semibold text-ink">{t.subject}</span>{t.ref}, {STATE[t.status].toLowerCase()}</p>
      <ol className="space-y-3" aria-label="Conversation" aria-live="polite">{list.map((m) => <li key={m.id} className={`max-w-[85%] ${m.side === "member" ? "ml-auto" : ""}`}><p className={`mb-0.5 text-[.875rem] text-soft ${m.side === "member" ? "text-right" : ""}`}>{m.side === "member" ? "You" : m.agent ? `${m.agent}, ${t.team}` : t.team}, {moment(m.created_at)}</p><div className={`whitespace-pre-line break-words rounded-[12px] px-3.5 py-2.5 ${m.side === "member" ? "bg-navy text-white" : "bg-sky"}`}>{m.body}</div></li>)}</ol>
      {t.waiting_for_us && !done && <Note>{t.open_now ? "Thank you. Someone from our team will answer here." : t.away} We expect to answer by {moment(t.first_reply_due)}. You can close this page, we email you too.</Note>}
      {done && !t.rating && <Rate send={(v) => act(async () => { await post("rate", v); await fresh(); }, "Thank you.")} />}{done && !!t.rating && <p className="text-soft">You gave us {t.rating} of 5. Thank you.</p>}</div>
    {over ? <p className="border-t border-line p-4 text-soft">This conversation is closed. Start a new question if you need more help.</p> : <form className="border-t border-line p-3" onSubmit={(e) => { e.preventDefault(); if (text.trim()) void act(async () => { await post("messages", { body: text }); setText(""); await fresh(); }); }}><label className="sr-only" htmlFor="help-say">Your message</label><textarea id="help-say" className="field" rows={2} maxLength={5000} placeholder={done ? "Still not solved? Write to us again." : "Write a message"} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && matchMedia("(pointer: fine)").matches) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} /><div className="mt-2 flex items-center justify-between gap-3"><button className="btn btn-main btn-small" disabled={busy || !text.trim()}>{busy ? "Sending…" : "Send"}</button>{!done && <button type="button" className="link text-[.95rem]" disabled={busy} onClick={() => act(async () => { await post("solved"); await fresh(); })}>My question is solved</button>}</div></form>}</>;
}
function Rate({ send }: { send: (v: Row) => void }) {
  const [n, setN] = useState(0), [note, setNote] = useState("");
  return <form className="rounded-[12px] bg-mist p-3" onSubmit={(e) => { e.preventDefault(); if (n) send({ rating: n, note: note || undefined }); }}><fieldset><legend className="font-semibold">How did we help you?</legend><div className="mt-2 flex gap-2">{[1, 2, 3, 4, 5].map((x) => <label key={x} className={`grid size-10 place-items-center rounded-[8px] border has-focus-visible:outline-3 has-focus-visible:outline-blue ${n === x ? "border-navy bg-navy font-semibold text-white" : "border-edge bg-surface"}`}><input type="radio" name="rating" value={x} className="sr-only" checked={n === x} onChange={() => setN(x)} />{x}</label>)}</div><p className="mt-1 text-[.875rem] text-soft">1 is poor, 5 is very good.</p></fieldset>{!!n && <><label className="mt-2 block" htmlFor="help-note">Anything we can do better? (optional)</label><textarea id="help-note" className="field mt-1" rows={2} maxLength={600} value={note} onChange={(e) => setNote(e.target.value)} /><button className="btn btn-main btn-small mt-2">Send</button></>}</form>;
}
