"use client";
import { useState } from "react";
import { countryName, day, feedFrom, feedLabel, moment, plural, type Field, type PageOf, type Row } from "@afrivexis/shared";
import { Pages, reason, Tabs, useSend, type AdminProps } from "./admin";
import { FeedRules } from "./admin-feed-rules";
import { FormButton, Head } from "@afrivexis/ui/area";
import { useApp, useLoad, View } from "@afrivexis/ui/client";
import { FeedCard } from "@afrivexis/ui/feed";
import { Badge, Empty, Note, Out, Status } from "@afrivexis/ui/ui";

const fields: Field[] = [
  { name: "title", label: "Headline", required: true, max: 200, help: "As the newspaper wrote it. Don’t make it stronger." }, { name: "source_name", label: "Who published it", required: true, placeholder: "Name of the newspaper or office" }, { name: "url", label: "Link to the article", kind: "url", required: true },
  { name: "why", label: "Why it matters to our readers", kind: "long", required: true, max: 300, help: "One or two sentences in your own words. Never copy text or pictures from the article." }, { name: "happened_on", label: "Date of the article", kind: "date", required: true },
  { name: "country_code", label: "Country", kind: "country", africa: true, help: "Leave it open when it is about all of Africa." }, { name: "sector_id", label: "Industry", kind: "sector" },
];
/** News from outside, and what everybody sees in the feed now. */
export function NewsFeed({ can }: AdminProps) {
  const { meta } = useApp(), [tab, set] = useState("news"), publish = can("content.publish");
  return <><Head title="News feed" intro="The feed fills itself with tenders, offers, finished work and lessons. Here you add news from outside, and take out what does not belong." />
    {publish && <Tabs label="Show" value={tab} set={set} items={{ news: "News from outside", now: "In the feed now", removed: "Taken out", ...(meta.features.feed_personal && { rules: "How it chooses" }) }} />}{tab === "rules" ? <FeedRules /> : tab === "now" ? <Now /> : tab === "removed" ? <Removed /> : <Headlines publish={publish} />}</>;
}
function Headlines({ publish }: { publish: boolean }) {
  const { meta } = useApp(), [page, setPage] = useState(1), l = useLoad<PageOf>(`/desk/feed/headlines?page=${page}`), send = useSend(l.reload), start = (h: Row) => Object.fromEntries(fields.map((f) => [f.name, h[f.name]]));
  return <><div className="mb-5 flex flex-wrap items-center justify-between gap-3"><p className="max-w-2xl text-soft">Choose news that helps people do business: a new rule, a road, a fund, a price. Each one stays for 21 days.</p><FormButton className="btn btn-main" label="Add a headline" fields={fields} done="Added. Someone publishes it next." send={(v) => send("POST", "/desk/feed/headlines", v)} /></div>
    {!!meta.features.second_person_review && <div className="mb-5"><Note>A second person publishes what you wrote. If you work alone, you can switch that off under Features, “second person review”.</Note></div>}
    <View from={l}>{(d) => d.items.length ? <><ul className="rows">{d.items.map((h) => <li key={h.id} className="flex flex-wrap items-start justify-between gap-3 py-4"><div className="min-w-0 max-w-2xl flex-1 basis-64"><p className="flex flex-wrap items-center gap-2"><Out className="link font-semibold" href={h.url}>{h.title}</Out>{h.status === "live" && h.over ? <Badge>Over</Badge> : <Status value={h.status} />}</p><p>{h.why}</p><p className="text-soft">{[h.source_name, day(h.happened_on), h.country_code ? countryName(h.country_code) : "All of Africa", h.mine ? "added by you" : `added by ${h.added_by}`].join(", ")}</p></div>
      <div className="flex flex-wrap gap-2">{h.status !== "ended" && <FormButton label="Edit" fields={fields} start={start(h)} done="Saved as a draft. It must be published again." send={(v) => send("PUT", `/desk/feed/headlines/${h.id}`, v)} />}{publish && h.status === "draft" && <FormButton className="btn btn-main btn-small" label="Publish" fields={[{ name: "read_it", label: "I opened the link, read the article, and the headline says the same", kind: "check" }, reason]} done="It is in the feed now." send={(v) => send("POST", `/desk/feed/headlines/${h.id}/status`, { ...v, live: true })} />}{publish && h.status === "live" && <FormButton className="btn btn-bad btn-small" label="Take down" fields={[reason]} send={(v) => send("POST", `/desk/feed/headlines/${h.id}/status`, { ...v, live: false })} />}</div></li>)}</ul><Pages d={d} go={setPage} /></> : <Empty title="No news from outside yet"><p>The feed works without it. Add a headline when there is something people should know.</p></Empty>}</View></>;
}
function Now() {
  const l = useLoad("/feed?size=40"), send = useSend(l.reload);
  return <><p className="mb-5 max-w-2xl text-soft">This is what a visitor sees first. Taking a post out leaves its own page open, so use the desk for that kind of post when the page itself is wrong.</p><View from={l}>{(d) => d.items.length ? <ul className="grid gap-4 xl:grid-cols-2">{d.items.map((c: Row) => <li key={c.key} className="grid min-w-0"><FeedCard c={{ ...c, picture: null }}><div className="mt-3 flex flex-wrap items-center gap-3 border-t border-line pt-3"><FormButton className="btn btn-bad btn-small" label="Take out" title={`Take out “${c.title}”`} fields={[reason]} done="It is out of the feed." send={(v) => send("POST", "/desk/feed/removed", { kind: c.kind, item_id: c.id, note: v.note })} />{!!c.more && <span className="text-soft">{plural(c.more, "more post")} from {feedFrom(c)}</span>}</div></FeedCard></li>)}</ul> : <Empty title="The feed is empty" />}</View></>;
}
function Removed() {
  const l = useLoad<Row[]>("/desk/feed/removed"), send = useSend(l.reload);
  return <View from={l}>{(d) => d.length ? <ul className="rows">{d.map((r) => <li key={r.kind + r.item_id} className="flex flex-wrap items-start justify-between gap-3 py-4"><div className="min-w-0 max-w-2xl"><p className="font-semibold">{r.title}</p><p>{r.reason}</p><p className="text-soft">{feedLabel({ kind: r.kind })}, taken out by {r.removed_by}, {moment(r.removed_at)}</p></div><FormButton label="Put back" fields={[reason]} done="It is in the feed again." send={(v) => send("DELETE", `/desk/feed/removed/${r.kind}/${r.item_id}?note=${encodeURIComponent(v.note)}`)} /></li>)}</ul> : <Empty title="Nothing was taken out" />}</View>;
}
