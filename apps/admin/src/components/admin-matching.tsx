"use client";
import { useState } from "react";
import { count, countryName, day, NEED_KIND, plural, WHY_NOT, type Field, type PageOf, type Row } from "@afrivexis/shared";
import { FormButton, Head } from "@afrivexis/ui/area";
import { Act, useLoad, View } from "@afrivexis/ui/client";
import Link from "@afrivexis/ui/link";
import { Note } from "@afrivexis/ui/ui";
import { Pages, Search, Table, useSend } from "./admin";

const wordForm: Field[] = [{ name: "word", label: "Word or words", required: true, max: 60, help: "As people write it, in any language, such as pompe solaire." }, { name: "means", label: "Means the same as", required: true, max: 40, help: "One plain English name, such as solar pump." }];
const share = (part: number, all: number) => all ? `${Math.round((100 * part) / all)}%` : "Nothing yet";

/** How well businesses are matched. Our team improves the words, never the place of one business. */
export function Matching() {
  const [q, setQ] = useState(""), [page, setPage] = useState(1), l = useLoad<Row>("/admin/matching"), w = useLoad<PageOf>(`/admin/matching/words?q=${encodeURIComponent(q)}&page=${page}`), send = useSend(l.reload, w.reload);
  return <><Head title="Matching" intro="How well needs and offers find each other. The numbers are of the last 30 days. Nobody can pay for a match, and nobody can move one up or down here." />
    <View from={l}>{({ numbers: n, reasons, nobody, worker }) => <>
      {worker.gave_up > 0 && <Note tone="bad" title={`${plural(worker.gave_up, "record")} could not be compared`}>The match worker tried eight times. Look at System health for the error.</Note>}
      {worker.oldest_seconds > 900 && <Note tone="warn" title="Matching is behind">{plural(worker.waiting, "change")} wait. The oldest waits for {plural(Math.round(worker.oldest_seconds / 60), "minute")}. Check that the match worker is running.</Note>}
      <dl className="grid grid-cols-2 gap-3 xl:grid-cols-4">{[["New needs", count(n.needs)], ["Needs with a match", share(n.needs_matched, n.needs)], ["Matches made", count(n.matches)], ["Of these, fit well", share(n.close, n.matches)], ["Asked to talk", count(n.asked)], ["Now talking", count(n.talking)], ["Marked as won", count(n.won)], ["Said it was not for them", count(n.not_helpful)]].map(([k, v]) => <div key={k} className="rounded-lg border border-line p-4"><dt className="text-soft">{k}</dt><dd className="text-[1.4rem] font-semibold">{v}</dd></div>)}</dl>
      <section className="mt-10"><h2>Why matches were turned down</h2>{reasons.length ? <Table head={["Reason", "Times", "Average points"]}>{reasons.map((r: Row) => <tr key={r.reason}><td>{WHY_NOT[r.reason as keyof typeof WHY_NOT]}</td><td>{count(r.n)}</td><td>{r.points} of 100</td></tr>)}</Table> : <p className="mt-1 text-soft">Nobody has given a reason yet.</p>}<p className="mt-3">A complaint about a business itself is under <Link className="link" href="/admin/reports">Reported problems</Link>.</p></section>
      <section className="mt-10"><h2>Needs that nobody in Africa fits</h2><p className="mt-1 text-soft">The newest 50. Is a word missing from the list below? Then teach it. If not, this is who to invite next: first a maker or dealer in Africa, then one abroad. In 30 days, {plural(n.only_abroad, "need")} found only sellers outside Africa.</p>{nobody.length ? <Table head={["Need", "Kind", "Country", "Abroad", "Since"]}>{nobody.map((x: Row) => <tr key={x.id}><td className="font-semibold">{x.title}</td><td>{NEED_KIND[x.kind as keyof typeof NEED_KIND]}</td><td>{countryName(x.country_code)}</td><td>{x.abroad ? "A seller fits" : "Nobody fits"}</td><td>{day(x.created_at)}</td></tr>)}</Table> : <p className="mt-3">Every open need has a match in Africa.</p>}</section></>}</View>
    <section className="mt-10"><div className="mb-3 flex flex-wrap items-center justify-between gap-3"><h2>Words that mean the same</h2><FormButton label="Teach a word" className="btn btn-main" fields={wordForm} send={(v) => send("PUT", "/admin/matching/words", v)} /></div><p className="mb-4 text-soft">A change works for everyone within a day.</p>
      <Search label="Find a word" onFind={(x) => { setQ(x); setPage(1); }} /><View from={w}>{(d) => d.items.length ? <><Table head={["Word", "Means", ""]}>{d.items.map((x) => <tr key={x.word}><td className="font-semibold">{x.word}</td><td>{x.means.replaceAll("_", " ")}</td><td><Act className="btn btn-bad btn-small" confirm={{ title: `Remove “${x.word}”?`, yes: "Remove" }} done="Removed." run={() => send("DELETE", `/admin/matching/words/${encodeURIComponent(x.word)}`)}>Remove</Act></td></tr>)}</Table><Pages d={d} go={setPage} /></> : <p>No word was found.</p>}</View></section></>;
}
