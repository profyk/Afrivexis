"use client";
import { useState } from "react";
import { day, TOPIC, type Row } from "@afrivexis/shared";
import { Decide, Tabs, useSend } from "./admin";
import { Act, useLoad, View } from "@afrivexis/ui/client";
import { FormButton, Head } from "@afrivexis/ui/area";
import { Prose } from "@afrivexis/ui/markdown";
import { Gallery } from "@afrivexis/ui/media";
import { Level } from "@afrivexis/ui/lists";
import { Labels } from "@afrivexis/ui/story";
import { Badge, Empty, Note, Out } from "@afrivexis/ui/ui";

const why = { name: "note", label: "Tell the merchant why", kind: "long" as const, required: true };
/** What the automatic check noticed. It cannot see what a picture shows, so nothing here is a decision. */
export function Warnings({ m, name }: { m: Row; name?: boolean }) {
  if (m.check_status === "due") return <Note title={name ? m.about : undefined}>The automatic check has not finished yet.</Note>;
  return m.warnings.length ? <Note tone="warn" title={name ? `Look closely: ${m.about}` : "Look closely"}>{m.warnings.map((w: Row) => w.text).join(" ")}</Note> : null;
}
/** One queue for what merchants write, and one for pictures and videos on pages that are already public. */
export function Stories() {
  const [tab, set] = useState("in_review"), l = useLoad(`/desk/stories?status=${tab === "media" ? "in_review" : tab}`), send = useSend(l.reload);
  const checks = [{ name: "looked", label: "I read the text, looked at every picture and watched every video", kind: "check" as const }, { name: "honest_label", label: "It teaches or informs, and it says so when it sells something", kind: "check" as const }];
  return <><Head title="Tutorials, news and pictures" intro="Look for scams, pictures of children, work that belongs to somebody else, and advice that could harm people. An automatic check puts items with a warning first. It finds copies, scam words and poor pictures, but it cannot see what a picture shows." /><Tabs label="Show" value={tab} set={set} items={{ in_review: `Posts to read${tab === "in_review" && l.data ? ` (${l.data.stories.length})` : ""}`, media: `Pictures and videos${l.data && tab !== "live" && tab !== "refused" ? ` (${l.data.media.length})` : ""}`, live: "Live", refused: "Sent back" }} />
    <View from={l}>{(d) => tab === "media" ? (d.media.length ? <ul className="grid gap-6 md:grid-cols-2">{d.media.map((m: Row) => <li key={m.id} className="box space-y-3"><p><span className="font-semibold">{m.merchant}</span><span className="block text-soft">Shown on: {m.shown_on}</span></p><Warnings m={m} /><Gallery media={[m]} />{m.kind === "picture" && <p className="text-soft">{m.about}</p>}<div className="flex flex-wrap gap-2"><Act className="btn btn-main btn-small" done="It is public now." run={() => send("POST", `/desk/media/${m.id}`, { approve: true })}>Show it</Act><FormButton className="btn btn-bad btn-small" label="Delete it" fields={[why]} send={(v) => send("POST", `/desk/media/${m.id}`, { approve: false, ...v })} /></div></li>)}</ul> : <Empty title="Nothing waiting" />)
      : d.stories.length ? <ul className="space-y-6">{d.stories.map((s: Row) => <li key={s.id} className="box"><div className="flex flex-wrap items-center gap-2"><Labels s={s} /><Badge>{TOPIC[s.topic as keyof typeof TOPIC]}</Badge><Level level={s.verification_level} /></div><h2 className="mt-2">{s.title}</h2><p className="text-soft">{s.merchant}, {day(s.updated_at)}</p><p className="my-3 font-medium">{s.summary}</p><Prose>{s.body}</Prose>{s.source_url && <p className="mt-3">Source: <Out href={s.source_url}>{s.source_url}</Out></p>}{tab === "in_review" && <div className="mt-4 space-y-3">{s.media.map((m: Row) => <Warnings key={m.id} m={m} name />)}</div>}<div className="mt-4"><Gallery media={s.media} /></div>{s.review_note && <div className="mt-4"><Note title="Last note">{s.review_note}</Note></div>}
        {tab !== "refused" && <div className="mt-5 flex flex-wrap gap-2">{tab === "live" ? <FormButton className="btn btn-bad btn-small" label="Take it down" fields={[why]} send={(v) => send("POST", `/desk/stories/${s.id}`, { approve: false, version: s.updated_at, ...v })} /> : <Decide yes="Publish" extra={checks} send={(approve, v) => send("POST", `/desk/stories/${s.id}`, { ...v, approve, version: s.updated_at })} />}</div>}</li>)}</ul> : <Empty title="Nothing here" />}</View></>;
}
