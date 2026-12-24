"use client";
import { Act, useApp } from "@afrivexis/ui/client";
import Link, { useGo } from "@afrivexis/ui/link";
/** Copies the gap into the person's own private ideas, where they answer the next questions. */
export function KeepIdea({ slug }: { slug: string }) {
  const { api, signedIn, meta } = useApp(), go = useGo();
  if (!meta.features.impact) return null;
  return <section className="rounded-[14px] bg-sun p-5"><h2 className="text-[1.2rem]">Could you do this?</h2><p className="mt-1">Keep it in your private list of ideas and work it out one question at a time.</p><div className="mt-4">{signedIn ? <Act className="btn btn-gold" run={async () => { await api(`/gaps/${slug}/idea`, { method: "POST" }); go("/impact/ideas"); }}>Keep this as my idea</Act> : <Link className="btn btn-gold" href={`/sign-in?next=${encodeURIComponent(`/gaps/${slug}`)}`}>Sign in to keep this idea</Link>}</div></section>;
}
