"use client";
import Link from "@afrivexis/ui/link";
import { moment, plural, type Row } from "@afrivexis/shared";
import { Act, useApp, useLoad } from "@afrivexis/ui/client";
import { Badge, Out } from "@afrivexis/ui/ui";
export function CampaignParts({ c }: { c: Row }) {
  const { api, signedIn } = useApp();
  const mine = useLoad(signedIn ? `/campaigns/${c.slug}` : null), me = mine.data?.me, done: string[] = me?.parts_done ?? [];
  const put = async (body: Row) => { await api(`/campaigns/${c.slug}/me`, { method: "PUT", body }); mine.reload(); };
  return <><ol className="rows">{c.parts.map((p: Row, i: number) => <li key={p.id} className="py-5"><div className="flex flex-wrap items-center gap-2"><h2 className="text-[1.2rem]">{i + 1}. {p.title}</h2>{done.includes(p.id) && <Badge tone="good">Done</Badge>}</div>{p.starts_at && <p className="text-soft">{moment(p.starts_at)}</p>}{p.minutes && <p className="text-soft">{plural(p.minutes, "minute")}</p>}<p className="mt-2 max-w-[42rem] whitespace-pre-line">{p.body}</p>{p.url && <p className="mt-2"><Out href={p.url}>{p.kind === "video" ? "Watch the video" : p.kind === "event" ? "Join the event" : "Read more"}</Out></p>}
    {signedIn && <Act className="btn btn-line btn-small mt-3" run={() => put({ part_id: p.id, done: !done.includes(p.id) })}>{done.includes(p.id) ? "Mark as not done" : "Mark as done"}</Act>}</li>)}</ol>
    {signedIn === false ? <p className="mt-4"><Link className="link" href={`/sign-in?next=/campaigns/${c.slug}`}>Sign in</Link> to keep your place.</p> : me !== undefined && <div className="mt-6 rounded-[10px] bg-mist p-4"><p className="font-semibold">Your details stay with Afrivexis</p><p className="mt-1">{c.sponsor} sees totals only. {me?.shared_contact_at ? "You agreed to let them contact you." : "You can choose to let them contact you."}</p><Act className="btn btn-line btn-small mt-3" done="Your choice is saved." run={() => put({ share_contact: !me?.shared_contact_at })}>{me?.shared_contact_at ? "Stop sharing my contact details" : `Let ${c.sponsor} contact me`}</Act></div>}</>;
}
