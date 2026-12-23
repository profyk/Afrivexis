"use client";
import QR from "qrcode";
import { useState } from "react";
import { day, device, moment, type Row } from "@afrivexis/shared";
import { supabase } from "./lib/supabase";
import { FormButton, Head } from "./area";
import { Act, useApp, useLoad, View } from "./client";
import { Badge, Note } from "./ui";

export function Security() {
  const { api, me, say } = useApp(), sessions = useLoad<Row[]>("/me/sessions"), [turn, setTurn] = useState(0), [setup, setSetup] = useState<{ id: string; qr: string; secret: string } | null>(null), [factors, setFactors] = useState<Row[] | null>(null);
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
      {setup ? <form className="mt-4 max-w-md space-y-4 rounded-[10px] bg-mist p-5" onSubmit={async (e) => { e.preventDefault(); const { error } = await a.mfa.challengeAndVerify({ factorId: setup.id, code: String(new FormData(e.currentTarget).get("code")).trim() }); if (error) return say("That code did not work. Use the newest one.", true); setSetup(null); setTurn(-1); say("Two-step sign-in is on."); }}><ol className="list-decimal space-y-3 pl-5"><li>Install an authenticator app, such as Google Authenticator, Microsoft Authenticator or 2FAS.</li><li>Scan this picture, or type the key.<img src={setup.qr} alt="Code to scan with your authenticator app" width={220} height={220} className="mt-2" /><code className="mt-2 block break-all">{setup.secret}</code></li><li>Type the six-digit code.</li></ol><label className="sr-only" htmlFor="code">Six-digit code</label><input id="code" name="code" className="field" inputMode="numeric" autoComplete="one-time-code" required /><button className="btn btn-main">Turn on</button></form> : !on.length && factors && <button type="button" className="btn btn-main mt-3" onClick={begin}>Set up two-step sign-in</button>}</section>
    <section className="mb-10"><h2>Password and email</h2><p className="mt-1">You sign in with {me!.email}.</p><div className="mt-3 flex flex-wrap gap-2"><FormButton label="Change password" fields={[{ name: "current", label: "Current password", kind: "password", required: true }, { name: "password", label: "New password", kind: "password", required: true, help: "At least 12 characters." }]} done="Password changed. Other devices are signed out." send={async (v) => { const x = await a.signInWithPassword({ email: me!.email, password: v.current }); if (x.error) throw new Error("Your current password is not right."); const { error } = await a.updateUser({ password: v.password }); if (error) throw new Error(error.message); await a.signOut({ scope: "others" }); sessions.reload(); }} /><FormButton label="Change email" fields={[{ name: "email", label: "New email", kind: "email", required: true }]} done="We sent a link to both addresses. Press both to finish." send={async (v) => { const { error } = await a.updateUser({ email: v.email }); if (error) throw new Error(error.message); }} /></div></section>
    <section><div className="flex flex-wrap items-center justify-between gap-3"><h2>Where you are signed in</h2><Act className="btn btn-line btn-small" done="Other devices are signed out." run={async () => { await a.signOut({ scope: "others" }); sessions.reload(); }}>Sign out everywhere else</Act></div><View from={sessions}>{(l) => <ul className="rows mt-2">{l.map((s) => <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div><p>{device(s.user_agent)} {s.current && <Badge tone="good">This device</Badge>}</p><p className="text-soft">Last used {moment(s.last_used)}</p></div>{!s.current && <Act className="btn btn-line btn-small" run={async () => { await api(`/me/sessions/${s.id}`, { method: "DELETE" }); sessions.reload(); }}>Sign out</Act>}</li>)}</ul>}</View></section></>;
}
