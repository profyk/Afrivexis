"use client";
import { useState, type ReactNode } from "react";
import { day, type Field, type Row } from "@afrivexis/shared";
import { Act, useApp, useLoad } from "@afrivexis/ui/client";
import { Form } from "@afrivexis/ui/form";
import { supabase } from "@afrivexis/ui/lib/supabase";
import Link from "@afrivexis/ui/link";

const Box = ({ title, children }: { title: string; children: ReactNode }) => <div className="wrap max-w-lg py-14"><h1>{title}</h1><div className="mt-3 space-y-4">{children}</div></div>;
/** The page behind an invitation. The person sees what they are joining, then chooses a password and sets up two-step sign-in. */
export function Join({ token }: { token: string }) {
  const { api, me } = useApp(), l = useLoad(`/staff-invitations/${token}`), [end, setEnd] = useState("");
  if (end) return <Box title="Thank you for telling us"><p>We told {end}. You can close this page.</p></Box>;
  if (l.error) return <Box title="This invitation does not work"><p>{l.error.message}</p><Link className="btn btn-line" href="/sign-in">Sign in</Link></Box>;
  if (!l.data) return <div className="wrap py-14"><div className="skeleton h-12 max-w-md" /><div className="skeleton mt-6 h-72" /></div>;
  const i: Row = l.data, here = `/join/${token}`;
  const fields: Field[] = [...(i.has_account ? [] : [{ name: "display_name", label: "Your name", required: true }, { name: "password", label: "Choose a password", kind: "password", required: true, help: "At least 12 characters. Three or four random words work well." }, { name: "adult", label: "I am 18 or older", kind: "check" }, { name: "accept_terms", label: "I accept the terms of use and have read the privacy notice", kind: "check" }] as Field[]), { name: "keep_private", label: "I will keep members’ information confidential, also after I leave", kind: "check", help: "The law asks this of everyone who works with personal information." }];
  return <div className="wrap grid gap-10 py-10 lg:grid-cols-[minmax(0,1fr)_26rem] lg:py-16">
    <section><p className="font-semibold text-bronze">{i.invited_by} invites you</p><h1 className="mt-1">Join the Afrivexis team as {i.job_title}</h1>{i.message && <blockquote className="mt-5 max-w-xl whitespace-pre-line rounded-[12px] bg-sun px-5 py-4">{i.message}</blockquote>}
      <h2 className="mt-8 !text-[1.15rem]">What you will do</h2><ul className="mt-2 max-w-xl space-y-3">{i.roles.map((r: Row) => <li key={r.code}><span className="font-semibold">{r.name}</span><span className="block text-soft">{r.description}.</span></li>)}</ul>{i.office && <p className="mt-4">You work for the {i.office}, and see the countries it looks after.</p>}
      <h2 className="mt-8 !text-[1.15rem]">What happens next</h2><ol className="mt-2 max-w-xl list-decimal space-y-1 pl-5"><li>{i.has_account ? "Sign in with the account you have." : "Choose a password."}</li><li>Set up two-step sign-in with an app on your phone.</li><li>The admin panel opens with the pages of your role.</li></ol></section>
    <section className="card h-fit !p-6" aria-label="Your answer"><p className="mb-5 text-soft">For {i.email}. Works until {day(i.expires_at)}.</p>
      {i.has_account && !i.signed_in_as_them ? <div className="space-y-4"><p>You have an account with this email address already. Sign in with it to answer.</p>{me && <p className="text-soft">You are signed in as {me.email} now.</p>}<Act className="btn btn-main w-full" run={async () => { if (me) await supabase().auth.signOut({ scope: "local" }); location.assign(`/sign-in?next=${encodeURIComponent(here)}`); }}>Sign in</Act></div>
        : <Form oneColumn submit="Join the team" fields={fields} start={{ display_name: i.display_name }} extra={i.has_account ? undefined : <><Link className="link" href="/legal/terms" target="_blank">Terms</Link><Link className="link" href="/legal/privacy" target="_blank">Privacy</Link></>} send={async (v) => { const r = await api(`/staff-invitations/${token}/accept`, { method: "POST", body: v }); if (r.new_account) await supabase().auth.signInWithPassword({ email: r.email, password: v.password }); location.assign("/account/security"); }} />}
      <div className="mt-6 border-t border-line pt-4"><Act className="link" confirm={{ title: "Decline this invitation?", text: `We tell ${i.invited_by}. The link stops working.`, yes: "Decline" }} run={async () => { await api(`/staff-invitations/${token}/decline`, { method: "POST" }); setEnd(i.invited_by); }}>No, thank you</Act></div></section></div>;
}
