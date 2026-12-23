"use client";
import Link from "@/components/link";
import { type Row } from "@afrivexis/shared";
import { Act, useApp, useLoad } from "./client";
import { Out } from "./ui";
export function EventJoin({ e }: { e: Row }) {
  const { api, signedIn } = useApp(), mine = useLoad(signedIn ? `/events/${e.id}` : null), d = mine.data;
  if (signedIn === false) return <Link className="btn btn-main w-full" href={`/sign-in?next=/events/${e.id}`}>Sign in to register</Link>;
  if (!d) return <div className="skeleton h-11" />;
  if (e.status !== "published") return <p>This event is {e.status}.</p>;
  return <div className="space-y-3">{d.registered ? <><p className="font-semibold text-good">You are registered.</p>{d.join_url && <p><Out href={d.join_url}>Open the online meeting</Out></p>}<Act run={async () => { await api(`/events/${e.id}/registration`, { method: "DELETE" }); mine.reload(); }}>Cancel my place</Act></> : <Act className="btn btn-main w-full" done="You are registered. We will remind you." run={async () => { await api(`/events/${e.id}/registration`, { method: "PUT" }); mine.reload(); }}>Register</Act>}</div>;
}
