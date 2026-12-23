"use client";
import QR from "qrcode";
import { useState } from "react";
import { day, device, moment, type Row } from "@afrivexis/shared";
import { supabase } from "./lib/supabase";
import { FormButton, Head } from "./area";
import Link from "./link";
import { Act, Modal, useApp, useLoad, View } from "./client";
import { Form } from "./form";
import { Badge, Note } from "./ui";

export function Security() {
  const { api, me, say, place, reloadMe } = useApp(), sessions = useLoad<Row[]>("/me/sessions"), [turn, setTurn] = useState(0), [setup, setSetup] = useState<{ id: string; qr: string; secret: string } | null>(null), [factors, setFactors] = useState<Row[] | null>(null);
  const a = supabase().auth;
  if (factors === null || turn < 0) a.mfa.listFactors().then(({ data }: { data: { all: Row[] } | null }) => { setFactors(data?.all ?? []); if (turn < 0) setTurn(0); });
  const on = factors?.filter((f) => f.status === "verified") ?? [];
  async function begin() {
    for (const f of factors ?? []) if (f.status !== "verified") await a.mfa.unenroll({ factorId: f.id });
    const { data, error } = await a.mfa.enroll({ factorType: "totp", friendlyName: `Authenticator ${new Date().toISOString().slice(0, 16)}`, issuer: "Afrivexis" });
    if (error || !data) return say("Two-step sign-in could not start. Try again.", true);
    setSetup({ id: data.id, secret: data.totp.secret, qr: await QR.toDataURL(data.totp.uri, { margin: 1, width: 220 }) });
  }
  return <><Head title="Security" />{me!.account_kind === "staff" && !on.length && factors && <div className="mb-6"><Note tone="warn" title="Staff must use two-step sign-in">Set it up here before you open the admin panel.</Note></div>}
    <section className="mb-10"><h2>Two-step sign-in</h2><p className="mt-1 text-soft">Even if someone learns your password, they cannot get in without your phone.</p>
      {on.map((f) => <div key={f.id} className="mt-3 flex flex-wrap items-center gap-3"><Badge tone="good">On</Badge>Since {day(f.created_at)}<Act className="btn btn-bad btn-small" confirm={{ title: "Turn off two-step sign-in?", yes: "Turn off" }} run={async () => { const { error } = await a.mfa.unenroll({ factorId: f.id }); if (error) throw error; await a.refreshSession(); setTurn(-1); }}>Turn off</Act></div>)}
      {setup ? <form className="mt-4 max-w-md space-y-4 rounded-[10px] bg-mist p-5" onSubmit={async (e) => { e.preventDefault(); const { error } = await a.mfa.challengeAndVerify({ factorId: setup.id, code: String(new FormData(e.currentTarget).get("code")).trim() }); if (error) return say("That code did not work. Use the newest one.", true); setSetup(null); setTurn(-1); say("Two-step sign-in is on."); await reloadMe(); }}><ol className="list-decimal space-y-3 pl-5"><li>Install an authenticator app, such as Google Authenticator, Microsoft Authenticator or 2FAS.</li><li>Scan this picture, or type the key.<img src={setup.qr} alt="Code to scan with your authenticator app" width={220} height={220} className="mt-2" /><code className="mt-2 block break-all">{setup.secret}</code></li><li>Type the six-digit code.</li></ol><label className="sr-only" htmlFor="code">Six-digit code</label><input id="code" name="code" className="field" inputMode="numeric" autoComplete="one-time-code" required /><button className="btn btn-main">Turn on</button></form> : !on.length ? factors && <button type="button" className="btn btn-main mt-3" onClick={begin}>Set up two-step sign-in</button> : <div className="mt-4 flex flex-wrap items-center gap-3"><button type="button" className="btn btn-line btn-small" onClick={begin}>Add a second phone or app</button>{place === "admin" && <Link className="btn btn-main btn-small" href="/admin">Open the admin panel</Link>}</div>}</section>
    {!!on.length && <RecoveryCodes />}
    <section className="mb-10"><h2>Password and email</h2><p className="mt-1">You sign in with {me!.email}.</p><div className="mt-3 flex flex-wrap gap-2"><FormButton label="Change password" fields={[{ name: "current", label: "Current password", kind: "password", required: true }, { name: "password", label: "New password", kind: "password", required: true, help: "At least 12 characters." }]} done="Password changed. Other devices are signed out." send={async (v) => { const x = await a.signInWithPassword({ email: me!.email, password: v.current }); if (x.error) throw new Error("Your current password is not right."); const { error } = await a.updateUser({ password: v.password }); if (error) throw new Error(error.message); await a.signOut({ scope: "others" }); sessions.reload(); }} /><FormButton label="Change email" fields={[{ name: "email", label: "New email", kind: "email", required: true }]} done="We sent a link to both addresses. Press both to finish." send={async (v) => { const { error } = await a.updateUser({ email: v.email }); if (error) throw new Error(error.message); }} /></div></section>
    <section><div className="flex flex-wrap items-center justify-between gap-3"><h2>Where you are signed in</h2><Act className="btn btn-line btn-small" done="Other devices are signed out." run={async () => { await a.signOut({ scope: "others" }); sessions.reload(); }}>Sign out everywhere else</Act></div><View from={sessions}>{(l) => <ul className="rows mt-2">{l.map((s) => <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div><p>{device(s.user_agent)} {s.current && <Badge tone="good">This device</Badge>}</p><p className="text-soft">Last used {moment(s.last_used)}</p></div>{!s.current && <Act className="btn btn-line btn-small" run={async () => { await api(`/me/sessions/${s.id}`, { method: "DELETE" }); sessions.reload(); }}>Sign out</Act>}</li>)}</ul>}</View></section></>;
}
/** Eight codes to keep on paper. Each one works once, when the phone with the authenticator is gone. */
function RecoveryCodes() {
  const { api, me } = useApp(), l = useLoad("/me/recovery-codes"), [codes, setCodes] = useState<string[] | null>(null);
  const make = async () => { setCodes((await api("/me/recovery-codes", { method: "POST" })).codes); l.reload(); };
  return <section className="mb-10"><h2>Recovery codes</h2><p className="mt-1 max-w-2xl text-soft">If you lose your phone, your password and one of these codes let you set up a new one. Keep them on paper, away from your phone and computer.</p><View from={l} rows={1}>{(d) => <><p className="mt-3 flex flex-wrap items-center gap-3">{d.left ? <><Badge tone={d.left < 3 ? "warn" : "good"}>{d.left} left</Badge>Made on {day(d.made_at)}</> : <Badge tone="warn">None yet</Badge>}<Act className={`btn btn-small ${d.left ? "btn-line" : "btn-main"}`} confirm={d.left ? { title: "Make new codes?", text: "The codes you have now stop working.", yes: "Make new codes" } : undefined} run={make}>{d.left ? "Make new codes" : "Make recovery codes"}</Act></p>{!d.left && me?.staff?.owner && <div className="mt-3"><Note tone="warn">You are the only owner, so nobody else can let you back in from the admin panel. Make these codes now.</Note></div>}</>}</View>
    <Modal open={!!codes} onClose={() => setCodes(null)} title="Your recovery codes"><p>Write these down or print them. We show them only once.</p><ul className="my-4 grid gap-2 rounded-[10px] bg-mist p-4 font-mono text-[1.05rem] sm:grid-cols-2">{codes?.map((c) => <li key={c}>{c}</li>)}</ul><div className="flex flex-wrap gap-2"><Act className="btn btn-main" done="Copied." run={() => navigator.clipboard.writeText(codes!.join("\n"))}>Copy</Act><button type="button" className="btn btn-line" onClick={() => setCodes(null)}>I kept them safe</button></div></Modal></section>;
}
/** After the password, for someone whose phone is gone. */
export function Recover() {
  const { api, signedIn, place } = useApp();
  if (signedIn === null) return <div className="skeleton h-40" />;
  if (!signedIn) return <><p>First sign in with your email and password. When we ask for the six-digit code, choose “Use a recovery code”.</p><Link className="btn btn-main mt-4" href="/sign-in">Sign in</Link></>;
  return <><Form oneColumn submit="Continue" fields={[{ name: "code", label: "Recovery code", required: true, help: "One of the eight codes you kept, for example ABCD-EFGH-JKLM-NPQR." }]} send={async (v) => { await api("/me/recover", { method: "POST", body: v }); await supabase().auth.refreshSession(); location.assign("/account/security"); }} />
    <div className="mt-8"><Note title="No codes?">{place === "admin" ? <p>Ask the owner of Afrivexis to reset your two-step sign-in. They will speak to you first to be sure it is you.</p> : <p><Link className="link" href="/support">Ask our team for help</Link>. We check that it is really you, so this takes longer.</p>}</Note></div><p className="mt-4 text-[.95rem] text-soft">We email you, and sign out your other devices, each time a code is used.</p></>;
}
