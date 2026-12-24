"use client";
import Link from "./link";
import { FEED_PROMISES, learnedText, topicFields, topicsChosen, topicsFrom, type Row } from "@afrivexis/shared";
import { Head } from "./area";
import { Act, useApp, useLoad, View } from "./client";
import { Form } from "./form";
import { Icon } from "./icon";
import { Empty, Note } from "./ui";

/** The topics someone chooses from, when joining and later. */
export function Topics({ submit, done, extra, industries, after }: { submit?: string; done?: string; extra?: React.ReactNode; industries?: boolean; after?: (d: Row) => unknown }) {
  const { api } = useApp(), l = useLoad("/feed/settings");
  return <View from={l}>{(d) => <Form oneColumn submit={submit} done={done} extra={extra} start={{ ...topicsChosen(d.topics), sectors: d.sectors }} fields={[...topicFields(d.topics), ...(industries ? [{ name: "sectors", label: "Industries you care about", kind: "sectors" as const }] : [])]}
    send={async (v) => { const r = await api<Row>("/feed/settings", { method: "PUT", body: { topics: topicsFrom(v), ...(industries && { sectors: v.sectors ?? [] }) } }); await after?.(r); }} />}</View>;
}

/** Everything the feed knows about a person: what they chose, what it learned, and the switch. */
export function FeedChoices() {
  const { api, reloadMe } = useApp(), l = useLoad("/feed/settings"), learned = (path: string) => async () => { await api(path, { method: "DELETE" }); l.reload(); };
  return <><Head title="My news feed" intro="Choose what you want to see. You can change it whenever you like."><Link className="btn btn-line" href="/feed?view=for_you">Open my feed</Link></Head>
    <Topics industries done="Saved. Your feed follows in a moment." after={reloadMe} /><p className="mt-4 text-soft">Your country and province count too. <Link className="link" href="/account/profile">Change them in your profile</Link>.</p>
    <View from={l}>{(d) => !d.available ? <div className="mt-8"><Note>The feed does not learn from anyone at the moment. The newest posts come first.</Note></div> : <>
      {d.personalise && <section className="mt-12 max-w-3xl"><h2>What the feed learned</h2><p className="mt-1.5 text-soft">From posts you opened, saved, shared or hid, and merchants you followed. It fades when you stop using it. This is what counts most. The full record is in <Link className="link" href="/account/privacy">your data</Link>.</p>
        {d.learned.length ? <><ul className="rows mt-3">{d.learned.map((x: Row) => <li key={x.tag} className="flex items-center justify-between gap-4 py-2.5"><div className="min-w-0"><p className="font-semibold first-letter:uppercase">{x.name}</p><p className="text-[.95rem] text-soft">{learnedText(x)}</p></div><Act className="link shrink-0" done="Forgotten." run={learned(`/feed/learned?tag=${encodeURIComponent(x.tag)}`)}><span aria-hidden="true">Forget</span><span className="sr-only">Forget {x.name}</span></Act></li>)}</ul><div className="mt-4"><Act confirm={{ title: "Forget everything it learned?", text: "Your topics and industries stay. What it learned from your use is erased and does not come back.", yes: "Forget everything" }} done="Everything is forgotten." run={learned("/feed/learned")}>Forget everything</Act></div></> : <div className="mt-3"><Empty title="Nothing yet"><p>Open, save or hide a few posts, and you see here what it makes of that.</p></Empty></div>}</section>}
      <section className="mt-12 max-w-3xl"><h2>{d.personalise ? "Personalising is on" : "Personalising is off"}</h2><p className="mb-4 mt-1.5 text-soft">{d.personalise ? "The posts that fit you best come first. Switch it off, and you see the newest first. We then erase what it learned." : "You see the newest posts first, and nothing is learned from what you do."}</p>
        <Act className={d.personalise ? "btn btn-line" : "btn btn-main"} done={d.personalise ? "Switched off, and what it learned is erased." : "Switched on."} run={async () => { await api("/feed/settings", { method: "PUT", body: { personalise: !d.personalise } }); l.reload(); }}>{d.personalise ? "Switch it off" : "Switch it on"}</Act></section>
      <section className="mt-12 max-w-3xl"><h2>What we promise</h2><ul className="mt-3 space-y-2.5">{FEED_PROMISES.map((x) => <li key={x} className="tick"><Icon name="checkmark-circle-outline" className="size-5" /><span>{x}</span></li>)}</ul></section></>}</View></>;
}
