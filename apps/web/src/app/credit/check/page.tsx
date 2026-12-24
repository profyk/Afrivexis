import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { ApiError, moment, query, type Row } from "@afrivexis/shared";
import { CONNECTED } from "@afrivexis/ui/lib/env";
import { get, meta } from "@afrivexis/ui/lib/server";
import { Note, PageHead } from "@afrivexis/ui/ui";

type P = { searchParams: Promise<{ ref?: string; digest?: string }> };
export const metadata: Metadata = { title: "Check a proof", robots: { index: false } };
export default async function Check({ searchParams }: P) {
  if (!CONNECTED) redirect("/credit");
  if (!(await meta()).features.credit) notFound();
  const p = await searchParams, ref = p.ref?.trim().toUpperCase(), digest = p.digest?.replace(/\s/g, "").toLowerCase();
  let r: Row | null = null, problem = "";
  if (ref && digest) try { r = await get(`/credit/check${query({ ref, digest })}`); } catch (e) { problem = e instanceof ApiError && e.status === 422 ? "The reference looks like AFX-7K2M-P9QD, and the fingerprint has 64 letters and numbers. Please copy them again." : "We could not check this now. Please try again later."; }
  return <div className="wrap max-w-3xl py-8"><PageHead back={{ href: "/credit", label: "Get the credit you deserve" }} title="Check a proof" intro="Somebody showed you an Afrivexis reference and fingerprint? See if they belong together. We tell you the date, never the content." />
    <form className="space-y-5"><div className="space-y-1.5"><label htmlFor="ref" className="block font-semibold">Reference</label><input id="ref" name="ref" className="field" defaultValue={p.ref} placeholder="AFX-7K2M-P9QD" autoComplete="off" required /></div><div className="space-y-1.5"><label htmlFor="digest" className="block font-semibold">Fingerprint</label><input id="digest" name="digest" className="field" defaultValue={p.digest} autoComplete="off" required /></div><button className="btn btn-main">Check</button></form>
    <div className="mt-6" aria-live="polite">{problem && <Note tone="bad">{problem}</Note>}{r && (r.match ? <Note tone="good" title="They belong together"><p>{r.by_staff ? "Our team wrote this step" : "We received this"} on {moment(r.made_at)}. It is step {r.step} of the report.</p><p className="mt-1">This proves a date. It is not a patent, a licence or a right to a mineral.</p></Note> : <Note tone="warn" title="They do not belong together">We have no step with this reference and fingerprint. The person may have deleted the report, or a letter is wrong.</Note>)}</div></div>;
}
