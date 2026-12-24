"use client";
import Link from "./link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type MouseEvent, type ReactNode } from "react";
import { ago, feedFacts, feedFrom, feedLabel, feedLook, feedNotice, feedQuery, feedSave, feedShare, feedSignal, isOutside, plural, query, WHY_NEW, type Row } from "@afrivexis/shared";
import { Act, useAct, useApp, useLoad, View } from "./client";
import { Icon, Tile } from "./icon";
import { SITE } from "./lib/env";
import { Report } from "./report";
import { Badge, Empty, Note, Out } from "./ui";

type Wanted = { view?: string; show?: string; country?: string };
const here = (w: Wanted) => `/feed${query(feedQuery(w))}`;
/** One merchant can stand on several cards and in the list beside them, so they tell each other when someone follows or stops. */
const FOLLOW = "feed:follow", tell = (id: string, on: boolean) => dispatchEvent(new CustomEvent(FOLLOW, { detail: { id, on } }));
function useFollows(heard: (id: string, on: boolean) => void) { useEffect(() => { const f = (e: Event) => { const { id, on } = (e as CustomEvent).detail; heard(id, on); }; addEventListener(FOLLOW, f); return () => removeEventListener(FOLLOW, f); }, [heard]); }
/** Follow a merchant, or stop. It needs to know what is true now, so it never guesses. */
export function FollowButton({ org, name, className = "btn btn-line" }: { org: string; name: string; className?: string }) {
  const { api, signedIn } = useApp(), l = useLoad(signedIn ? "/feed/merchants" : null), on = !!l.data?.following.some((x: Row) => x.id === org);
  if (!l.data && !l.error) return <div className="skeleton h-11" />;
  return <Act className={className} done={on ? `You no longer follow ${name}.` : `You follow ${name}. Its new posts are in your news feed.`} run={async () => { await api(`/companies/${org}/follow`, { method: on ? "DELETE" : "PUT" }); l.reload(); }}>{on ? "Following. Press to stop" : "Follow"}</Act>;
}

/** One card. The whole card opens the post, and the buttons below it stay apart. */
export function FeedCard({ c, note, children, first, level = 2, onOpen }: { c: Row; note?: string[]; children?: ReactNode; first?: boolean; level?: 2 | 3; onOpen?: () => void }) {
  const label = feedNotice(c), facts = feedFacts(c), title = "cover font-head text-[1.1rem] font-semibold leading-snug hover:underline", from = feedFrom(c), H = level === 2 ? "h2" : "h3";
  return <article className="card card-link min-w-0" onClickCapture={onOpen && ((e: MouseEvent) => { if ((e.target as Element).closest("a.cover")) onOpen(); })}>
    <div className="flex items-center gap-3"><Tile {...feedLook(c)} /><div className="min-w-0"><p className="flex flex-wrap items-center gap-x-2 gap-y-1"><span className="font-semibold">{feedLabel(c)}</span>{label && <Badge tone={label.tone} long>{label.text}</Badge>}</p>
      <p className="text-[.925rem] text-soft">{c.merchant?.page ? <Link className="hover:underline" href={`/companies/${c.merchant.page}`}>{from}</Link> : from}{c.at && <> · <time dateTime={c.at} suppressHydrationWarning>{ago(c.at)}</time></>}</p></div></div>
    <div className={c.picture ? "mt-3 gap-4 sm:grid sm:grid-cols-[minmax(0,1fr)_11rem]" : "mt-3"}><div className="min-w-0"><H className="text-[1.1rem]">{isOutside(c) ? <Out className={title} href={c.link}>{c.title}</Out> : <Link className={title} href={c.link}>{c.title}</Link>}</H>{c.text && <p className="mt-1.5 line-clamp-3">{c.text}</p>}{!!facts.length && <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[.95rem] font-medium">{facts.map((x) => <li key={x}>{x}</li>)}</ul>}</div>
      {c.picture && <img src={c.picture.url} alt="" loading={first ? undefined : "lazy"} decoding="async" className="skip-low aspect-[16/9] w-full rounded-[10px] bg-mist object-cover max-sm:mt-3 sm:aspect-[4/3]" />}</div>
    {isOutside(c) && <p className="mt-2 text-[.925rem] text-soft">Opens at {c.source}. We did not write it.</p>}
    {!!note?.length && <p className="mt-2 text-[.925rem] text-good">{note[0]}</p>}{children}</article>;
}

/** A card with what people can do with it. Hiding leaves a line behind, so one wrong press is easy to undo. */
function Post({ c, first, saved, onSaved }: { c: Row; first?: boolean; saved?: boolean; onSaved?: () => void }) {
  const { api, signedIn, me, t, meta } = useApp(), { act, busy } = useAct(), [now, set] = useState<Row>({}), [open, setOpen] = useState(false), [gone, setGone] = useState<"" | "post" | "merchant">("");
  const x: Row = { ...c, ...now }, m = c.merchant, follows = now.following ?? m?.following, mine = me?.organisations.some((o: Row) => o.id === m?.id), way = "min-h-9 font-semibold text-blue hover:underline";
  const owner = m?.id; useFollows(useCallback((id, on) => { if (id === owner) set((o) => ({ ...o, following: on })); }, [owner]));
  const hide = (what: "post" | "merchant") => act(async () => { await api("/feed/marks", { method: "PUT", body: { kind: what === "post" ? c.kind : "merchant", item_id: what === "post" ? c.id : m.id, mark: "hidden" } }); setGone(what); });
  const noticed = (what: "opened" | "shared") => { if (signedIn && meta.features.feed_personal) { const [path, body] = feedSignal(c, what); void api(path, { method: "POST", body }).catch(() => null); } };
  if (gone) return <div className="card flex flex-wrap items-center justify-between gap-3"><p role="status">{gone === "post" ? "You won’t see this post again." : `You won’t see posts from ${m.name}.`}</p><button type="button" className="link" disabled={busy} onClick={() => act(async () => { await api(`/feed/marks/hidden/${gone === "post" ? `${c.kind}/${c.id}` : `merchant/${m.id}`}`, { method: "DELETE" }); setGone(""); })}>Undo</button></div>;
  return <FeedCard c={c} first={first} note={x.why} onOpen={() => noticed("opened")}><div className="-mb-2 mt-3 flex flex-wrap items-center gap-x-5 gap-y-1 border-t border-line pt-1.5">
    {signedIn ? <button type="button" className={way} disabled={busy} aria-pressed={!!x.saved} aria-label={`${x.saved ? t("act.saved") : t("act.save")}: ${c.title}`} onClick={() => act(async () => { const [path, method, body] = feedSave(x); await api(path, { method, body }); set({ ...now, saved: !x.saved }); if (x.saved) onSaved?.(); }, x.saved ? "Removed from your saved list." : "Saved.")}>{x.saved ? t("act.saved") : t("act.save")}</button> : signedIn === false && <Link className={`${way} inline-flex items-center`} aria-label={`Sign in to save: ${c.title}`} href="/sign-in?next=/feed">{t("act.save")}</Link>}
    <a className={`${way} inline-flex items-center`} aria-label={`Share by WhatsApp: ${c.title}`} href={`https://wa.me/?text=${encodeURIComponent(feedShare(c, SITE))}`} target="_blank" rel="noopener noreferrer" onClick={() => noticed("shared")}>{t("act.share")}</a>
    {signedIn && m && !mine && <button type="button" className={way} disabled={busy} aria-label={follows ? `Stop following ${m.name}` : `Follow ${m.name}`} onClick={() => act(async () => { await api(`/companies/${m.id}/follow`, { method: follows ? "DELETE" : "PUT" }); tell(m.id, !follows); }, follows ? `You no longer follow ${m.name}.` : `You follow ${m.name}.`)}>{follows ? "Following" : "Follow"}</button>}
    {signedIn && !saved && <button type="button" className={`${way} ml-auto`} aria-expanded={open} aria-label={`More choices for ${c.title}`} onClick={() => setOpen(!open)}>More</button>}{signedIn === false && isOutside(c) && <span className="ml-auto"><Report type="headline" id={c.id} /></span>}
    {open && <div className="flex w-full flex-wrap gap-x-5 gap-y-2 pb-1 pt-2"><div className="w-full rounded-[10px] bg-mist px-4 py-3"><p className="font-semibold">Why am I seeing this?</p><ul className="mt-1 list-disc pl-5">{(x.why?.length ? x.why : [WHY_NEW]).map((w: string) => <li key={w}>{w}</li>)}</ul><Link className="link mt-1 inline-block py-1" href="/account/feed">Change what you see</Link></div><button type="button" className="link" disabled={busy} onClick={() => hide("post")}>Hide this post</button>{m && !mine && <button type="button" className="link" disabled={busy} onClick={() => hide("merchant")}>Hide everything from {m.name}</button>}{isOutside(c) && <Report type="headline" id={c.id} />}</div>}
  </div>{!!c.more && m?.page && <p className="mt-1"><Link className="link inline-block py-1" href={`/companies/${m.page}`}>{plural(c.more, "more new post")} from {m.name}</Link></p>}</FeedCard>;
}
const Paid = ({ s }: { s: Row }) => <aside aria-label="Advertisement" className="card bg-mist"><p><Badge tone="gold" long>Sponsored by {s.sponsor}</Badge></p><p className="font-head mt-2 font-semibold"><Out className="hover:underline" href={s.url}>{s.title}</Out></p><p className="mt-1">{s.body}</p></aside>;

/** The list itself. A visitor gets what the server drew. Someone signed in gets their own, without what they hid. */
export function Feed({ first, plain, ...w }: { first: Row; plain?: boolean } & Wanted) {
  const { api, me, signedIn, meta } = useApp(), router = useRouter(), toMine = !!plain && !!me && !!meta.features.feed_personal;
  // Someone who signed in and just opens the feed gets their own. "Everything" stays one press away.
  useEffect(() => { if (toMine) router.replace("/feed?view=for_you"); }, [toMine, router]);
  const mine = !!signedIn && !!me, personal = !!w.view && w.view !== "all", own = useLoad(mine ? here(w) : null), { act, busy } = useAct();
  const [older, setOlder] = useState<{ items: Row[]; next: string | null; of: boolean } | null>(null), base = mine && own.data ? own.data : first;
  if (personal && signedIn === false) return <Empty title={w.view === "following" ? "Follow the businesses you care about" : "A news feed made for you"}><p>{w.view === "following" ? "Join free, press Follow on any merchant’s page, and their new posts are here." : "Join free and choose your topics, country and industries. The feed gets better the more you use it."}</p><p className="mt-4 flex flex-wrap justify-center gap-2"><Link className="btn btn-main" href="/sign-up">Join free</Link><Link className="btn btn-line" href={`/sign-in?next=${encodeURIComponent(here(w))}`}>Sign in</Link></p></Empty>;
  if (personal && !own.data) return <View from={own} rows={4}>{() => null}</View>;
  const more = older?.of === mine ? older : null, items: Row[] = [...new Map([...base.items, ...(more?.items ?? [])].map((c: Row) => [c.key, c])).values()], next = more ? more.next : base.next;
  if (!items.length) return w.view === "following" ? <Empty title={own.data?.you?.follows ? "Nothing new from the merchants you follow" : "You don’t follow anyone yet"}><p>Open a merchant’s page and press Follow. <Link className="link" href="/companies">Find merchants</Link></p></Empty> : <Empty title="Nothing here yet"><p>Try another kind or country, or <Link className="link" href="/feed?view=all">see everything</Link>.</p></Empty>;
  return <>{w.view === "for_you" && own.data && (own.data.you?.country_code && (own.data.you.topics || own.data.you.sectors) ? own.data.order === "newest" && meta.features.feed_personal && !own.data.you.personalise && <p className="mb-4 text-soft">You switched personalising off, so the newest posts come first. <Link className="link" href="/account/feed">Change this</Link></p> : <div className="mb-4"><Note title="Tell us what interests you"><Link className="link" href="/account/feed">Choose your topics</Link>, and the posts that fit you come first.</Note></div>)}
    <ol className="grid gap-4" aria-label="Posts">{items.flatMap((c, i) => [...(i === 3 && base.sponsor ? [<li key="sponsor"><Paid s={base.sponsor} /></li>] : []), <li key={c.key} className="min-w-0"><Post c={c} first={i < 2} /></li>])}</ol>
    {next ? <p className="mt-6"><Link className="btn btn-line w-full" aria-disabled={busy} href={here(w) + (here(w).includes("?") ? "&" : "?") + `cursor=${next}`} onClick={(e) => { e.preventDefault(); if (!busy) act(async () => { const r = await api(`/feed${query(feedQuery({ ...w, cursor: next }))}`); setOlder({ items: [...(more?.items ?? []), ...r.items], next: r.next, of: mine }); }); }}>{busy ? "Loading…" : "Show older posts"}</Link></p> : <p className="mt-6 text-center text-soft">You have seen everything that is open now.</p>}</>;
}

/** Whom someone follows and hid, beside the feed. */
export function FeedPeople() {
  const { api, signedIn } = useApp(), l = useLoad(signedIn ? "/feed/merchants" : null); useFollows(l.reload);
  if (!signedIn) return <section className="box"><h2 className="text-[1.15rem]">Make it yours</h2><ul className="mt-3 space-y-2.5">{["See your own country and industries first", "Follow merchants and hear about their new posts", "Save a post for later, or hide what you don’t want"].map((x) => <li key={x} className="tick"><Icon name="checkmark-circle-outline" className="size-5" /><span>{x}</span></li>)}</ul><Link className="btn btn-gold mt-4 w-full" href="/sign-up">Join free</Link></section>;
  return <section className="box"><p className="mb-4 border-b border-line pb-4"><Link className="btn btn-line w-full" href="/account/feed">Choose your topics</Link></p><h2 className="text-[1.15rem]">Merchants you follow</h2><View from={l} rows={2}>{(d) => <>{d.following.length ? <ul className="rows mt-2 max-h-96 overflow-y-auto" tabIndex={0} aria-label="Merchants you follow">{d.following.map((o: Row) => <li key={o.id} className="flex items-center justify-between gap-3 py-2">{o.page ? <Link className="min-w-0 font-medium hover:underline" href={`/companies/${o.page}`}>{o.name}</Link> : <span className="min-w-0 font-medium">{o.name}</span>}<Act className="link shrink-0" run={async () => { await api(`/companies/${o.id}/follow`, { method: "DELETE" }); tell(o.id, false); }}><span aria-hidden="true">Stop</span><span className="sr-only">Stop following {o.name}</span></Act></li>)}</ul> : <p className="mt-2 text-soft">Nobody yet. Press Follow on a post or on a <Link className="link" href="/companies">merchant’s page</Link>.</p>}
    {(!!d.hidden.length || !!d.hidden_posts) && <details className="mt-4 border-t border-line pt-3"><summary className="font-semibold text-blue">What you hid</summary><ul className="rows mt-1">{d.hidden.map((o: Row) => <li key={o.id} className="flex items-center justify-between gap-3 py-2"><span className="min-w-0">{o.name}</span><Act className="link shrink-0" done="Shown again. Open the page once more to see it." run={async () => { await api(`/feed/marks/hidden/merchant/${o.id}`, { method: "DELETE" }); l.reload(); }}><span aria-hidden="true">Show again</span><span className="sr-only">Show {o.name} again</span></Act></li>)}{!!d.hidden_posts && <li className="flex items-center justify-between gap-3 py-2"><span>{plural(d.hidden_posts, "post")}</span><Act className="link shrink-0" done="Shown again. Open the page once more to see them." run={async () => { await api("/feed/hidden", { method: "DELETE" }); l.reload(); }}><span aria-hidden="true">Show again</span><span className="sr-only">Show hidden posts again</span></Act></li>}</ul></details>}</>}</View></section>;
}

/** Saved posts, on the page with saved opportunities. */
export function FeedSaved() {
  const l = useLoad("/feed/saved");
  return <section className="mb-10"><h2 className="mb-3">Saved from the news feed</h2><View from={l} rows={2}>{(d) => <>{d.items.length ? <ul className="grid gap-4">{d.items.map((c: Row) => <li key={c.key} className="min-w-0"><Post c={c} saved onSaved={l.reload} /></li>)}</ul> : <Empty title="No saved posts"><Link className="link" href="/feed">Open the news feed</Link></Empty>}{!!d.gone && <p className="mt-3 text-soft">{plural(d.gone, "saved post")} {d.gone === 1 ? "is" : "are"} no longer public, for example because it was sold.</p>}</>}</View></section>;
}
