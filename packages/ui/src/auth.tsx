"use client";
import Link, { useGo } from "./link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import type { Row } from "@afrivexis/shared";
import { START } from "./lib/places";
import { supabase } from "./lib/supabase";
import { Act, useApp } from "./client";
import { Form } from "./form";
import { CONNECTED } from "./lib/env";
import { Password } from "./password";
import { Note } from "./ui";

export const MIN = 12;
/** Only pages of this site, so a link cannot send anyone elsewhere after signing in. */
export const safeNext = (n: string | null, start: string) => n && /^\/[a-z]/i.test(n) && !n.includes("\\") ? n : start;
/** Loads the page fresh. Pages that were fetched while nobody was signed in would send the person back to the sign-in form. */
const arrive = (path: string) => window.location.replace(path);
const say = (m: string) => /invalid login/i.test(m) ? "The email or password is not right." : /not confirmed/i.test(m) ? "Confirm your email first. Look for our message in your inbox." : /rate|too many/i.test(m) ? "Too many tries. Wait a few minutes." : /pwned|weak|leaked/i.test(m) ? "This password is easy to guess or was leaked before. Choose another." : m;

export const AuthBox = ({ title, intro, children }: { title: string; intro?: ReactNode; children: ReactNode }) => <div className="wrap max-w-lg py-10"><h1>{title}</h1>{intro && <div className="mt-2 text-soft">{intro}</div>}<div className="mt-6">{children}</div></div>;
export const Text = ({ label, help, ...p }: React.ComponentProps<"input"> & { label: string; help?: string }) => <div className="space-y-1.5"><label className="block font-semibold" htmlFor={p.id ?? p.name}>{label}</label>{help && <p id={`${p.name}-help`} className="text-[.925rem] text-soft">{help}</p>}{p.type === "password" ? <Password id={p.name} aria-describedby={help ? `${p.name}-help` : undefined} {...p} /> : <input id={p.name} className="field" aria-describedby={help ? `${p.name}-help` : undefined} {...p} />}</div>;
export const Problem = ({ children }: { children?: string }) => children ? <p role="alert" className="rounded-[8px] bg-badbg px-4 py-3 font-semibold text-bad">{children}</p> : null;

/** `join` is off where the page already has its own way to join. */
export function SignIn({ join = true }: { join?: boolean }) {
  const { t, place } = useApp(), next = safeNext(useSearchParams().get("next"), START[place]);
  const [factor, setFactor] = useState<string | null>(null), [problem, setProblem] = useState(""), [busy, setBusy] = useState(false), [email, setEmail] = useState(""), [sent, setSent] = useState(false);
  const go = () => arrive(next);
  useEffect(() => { supabase().auth.mfa.getAuthenticatorAssuranceLevel().then(async ({ data }: { data: Row | null }) => { if (data?.currentLevel === "aal1" && data.nextLevel === "aal2") setFactor((await supabase().auth.mfa.listFactors()).data?.totp[0]?.id ?? null); }); }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setBusy(true); setProblem("");
    const f = new FormData(e.currentTarget), a = supabase().auth;
    if (factor) { const { error } = await a.mfa.challengeAndVerify({ factorId: factor, code: String(f.get("code")).trim() }); setBusy(false); return error ? setProblem("That code did not work. Use the newest one.") : go(); }
    const { error } = await a.signInWithPassword({ email: email.trim(), password: String(f.get("password")) });
    if (error) { setBusy(false); return setProblem(say(error.message)); }
    const { data } = await a.mfa.getAuthenticatorAssuranceLevel();
    setBusy(false);
    if (data?.nextLevel === "aal2" && data.currentLevel !== "aal2") setFactor((await a.mfa.listFactors()).data?.totp[0]?.id ?? null); else go();
  }
  if (!CONNECTED) return <div className="space-y-5"><Note title="Sign-in opens soon">Accounts are not switched on yet. This is how the page will look.</Note><fieldset disabled className="space-y-5 opacity-70"><Text name="email" type="email" label={t("auth.email")} /><Text name="password" type="password" label={t("auth.password")} /><button type="button" className="btn btn-main w-full">{t("auth.sign_in")}</button></fieldset></div>;
  return <form onSubmit={submit} className="space-y-5"><Problem>{problem}</Problem>
    {factor ? <><Text key="code" name="code" label="Six-digit code" help="Open your authenticator app." inputMode="numeric" autoComplete="one-time-code" required autoFocus /><p className="text-[.95rem] text-soft">Lost your phone? <Link className="link" href="/contact?topic=support">Ask us to help you recover the account</Link>.</p></> : <><Text name="email" type="email" label={t("auth.email")} autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /><Text name="password" type="password" label={t("auth.password")} autoComplete="current-password" required /></>}
    <button className="btn btn-main w-full" disabled={busy}>{busy ? "Checking…" : factor ? "Confirm" : t("auth.sign_in")}</button>
    {!factor && <div className="flex flex-wrap justify-between gap-3"><Link className="link" href="/reset-password">I forgot my password</Link>{join && place !== "admin" && <Link className="link" href={`/sign-up${next === START[place] ? "" : `?next=${encodeURIComponent(next)}`}`}>Join free</Link>}</div>}
    {problem.startsWith("Confirm your email") && <button type="button" className="link" disabled={sent} onClick={async () => { await supabase().auth.resend({ type: "signup", email: email.trim(), options: { emailRedirectTo: location.origin } }); setSent(true); }}>{sent ? "Sent. Check your inbox and spam folder." : "Send the email again"}</button>}</form>;
}

export function SignUp() {
  const { meta, place } = useApp(), params = useSearchParams();
  const [problem, setProblem] = useState(""), [busy, setBusy] = useState(false), [sent, setSent] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setProblem("");
    const f = new FormData(e.currentTarget), password = String(f.get("password"));
    if (password.length < MIN) return setProblem(`Use at least ${MIN} characters. Three or four random words work well.`);
    setBusy(true);
    const email = String(f.get("email")).trim(), next = params.get("next");
    const { error } = await supabase().auth.signUp({ email, password, options: { emailRedirectTo: location.origin, data: { display_name: String(f.get("name")).trim(), country: f.get("country"), adult: f.get("adult") === "on", accepted_terms: meta.legal_versions.terms, marketing: f.get("marketing") === "on" } } });
    setBusy(false);
    if (error) return setProblem(say(error.message));
    if (next) sessionStorage.setItem("next", safeNext(next, START[place]));
    setSent(email);
  }
  if (sent) return <Note tone="good" title="Check your email"><p>We sent a link to {sent}. Press it to finish joining. If nothing arrives in a few minutes, look in your spam folder.</p></Note>;
  return <form onSubmit={submit} className="space-y-5"><Problem>{problem}</Problem><Text name="name" label="Your name" autoComplete="name" required minLength={2} maxLength={120} /><Text name="email" type="email" label="Email" autoComplete="email" required /><Text name="password" type="password" label="Password" autoComplete="new-password" required minLength={MIN} help={`At least ${MIN} characters. Three or four random words work well.`} />
    <div className="space-y-1.5"><label htmlFor="country" className="block font-semibold">Country</label><select id="country" name="country" className="field" defaultValue="ZA">{meta.countries.filter((c: Row) => ["active", "live"].includes(c.status)).map((c: Row) => <option key={c.code} value={c.code}>{c.name}</option>)}{!!meta.seller_countries?.length && <optgroup label="Outside Africa, to sell to Africa">{meta.seller_countries.map((c: Row) => <option key={c.code} value={c.code}>{c.name}</option>)}</optgroup>}</select></div>
    <label className="flex gap-3"><input type="checkbox" name="adult" required className="mt-1 size-5 shrink-0 accent-tick" />I am 18 or older</label>
    <label className="flex gap-3"><input type="checkbox" name="terms" required className="mt-1 size-5 shrink-0 accent-tick" /><span>I accept the <Link className="link" href="/legal/terms" target="_blank">terms of use</Link> and have read the <Link className="link" href="/legal/privacy" target="_blank">privacy notice</Link></span></label>
    <label className="flex gap-3"><input type="checkbox" name="marketing" className="mt-1 size-5 shrink-0 accent-tick" />Send me news from Afrivexis now and then (optional)</label>
    <button className="btn btn-main w-full" disabled={busy}>{busy ? "Creating your account…" : "Join free"}</button><p>Already a member? <Link className="link" href="/sign-in">Sign in</Link></p></form>;
}

export function ConfirmEmail() {
  const { place } = useApp(), p = useSearchParams(), router = useRouter(), hash = p.get("token_hash"), type = p.get("type");
  const [problem, setProblem] = useState("");
  const kind = (["email", "recovery", "email_change", "signup", "invite"] as const).find((x) => x === type);
  if (!hash || !kind) return <Note tone="bad" title="This link is not complete">Copy the whole link from the email, or ask for a new one.</Note>;
  // A button, because some mail programs open links by themselves and would use the link up.
  return <div className="space-y-4"><Problem>{problem}</Problem><Act className="btn btn-main w-full" run={async () => {
    const { error } = await supabase().auth.verifyOtp({ token_hash: hash, type: kind });
    if (error) return setProblem("This link has expired or was already used. Sign in, or ask for a new one.");
    if (kind === "recovery") return router.replace("/reset-password?step=new");
    const next = safeNext(sessionStorage.getItem("next"), START[place]); sessionStorage.removeItem("next"); arrive(next === START[place] && kind === "email" ? "/welcome" : next);
  }}>{kind === "recovery" ? "Choose a new password" : "Confirm my email"}</Act>{problem && <p><Link className="link" href="/sign-in">Sign in</Link> or <Link className="link" href="/reset-password">reset your password</Link></p>}</div>;
}

export function ResetPassword() {
  const { place } = useApp(), step = useSearchParams().get("step"), router = useRouter();
  const [sent, setSent] = useState(false), [problem, setProblem] = useState("");
  if (step === "new") return <form className="space-y-5" onSubmit={async (e) => { e.preventDefault(); const password = String(new FormData(e.currentTarget).get("password")); if (password.length < MIN) return setProblem(`Use at least ${MIN} characters.`); const { error } = await supabase().auth.updateUser({ password }); if (error) return setProblem(say(error.message)); await supabase().auth.signOut({ scope: "others" }); router.replace(START[place]); }}><Problem>{problem}</Problem><Text name="password" type="password" label="New password" autoComplete="new-password" required help={`At least ${MIN} characters. Other devices will be signed out.`} /><button className="btn btn-main w-full">Save new password</button></form>;
  if (sent) return <Note tone="good" title="Check your email">If an account uses that address, a link is on its way. It works for one hour.</Note>;
  return <form className="space-y-5" onSubmit={async (e) => { e.preventDefault(); await supabase().auth.resetPasswordForEmail(String(new FormData(e.currentTarget).get("email")).trim(), { redirectTo: location.origin }); setSent(true); }}><Text name="email" type="email" label="Email" autoComplete="email" required /><button className="btn btn-main w-full">Send me a link</button></form>;
}

export function Welcome() {
  const { api, me, signedIn, meta, place, reloadMe } = useApp(), router = useRouter();
  if (signedIn === false) return <Link className="btn btn-main" href="/sign-in">Sign in</Link>;
  if (!me) return <Form oneColumn submit="Finish joining" start={{ country: "ZA" }} fields={[{ name: "display_name", label: "Your name", required: true }, { name: "country", label: "Country", kind: "country", required: true }, { name: "adult", label: "I am 18 or older", kind: "check" }, { name: "accept_terms", label: "I accept the terms of use and have read the privacy notice", kind: "check" }]} extra={<><Link className="link" href="/legal/terms" target="_blank">Terms</Link><Link className="link" href="/legal/privacy" target="_blank">Privacy</Link></>} send={async (v) => { await api("/me/complete", { method: "POST", body: v }); await reloadMe(); }} />;
  return <Form oneColumn submit="Show me what fits" extra={<Link className="link" href={START[place]}>Skip for now</Link>} start={{ labels: me.profile.labels, sectors: me.sectors, region_id: me.profile.region_id }} fields={[{ name: "labels", label: "What describes you?", kind: "many", options: [["entrepreneur", "Entrepreneur"], ["student", "Student"], ["job_seeker", "Looking for work"], ["sme", "Small business owner"], ["informal_business", "Informal business"], ["farmer", "Farmer"], ["investor", "Investor"], ["government", "Government official"], ["ngo", "NGO worker"]].map(([value, label]) => ({ value, label })) }, { name: "sectors", label: "Sectors you care about", kind: "sectors" }, { name: "region_id", label: "Province or region", kind: "region" }]}
    send={async (v) => { await api("/me", { method: "PATCH", body: { ...v, onboarded: true } }); await reloadMe(); router.push(place === "site" && v.labels.length && meta.features.impact && v.labels.includes("entrepreneur") ? "/impact" : START[place]); }} />;
}

export function Invitation({ token }: { token: string }) {
  const { api, signedIn, reloadMe } = useApp(), open = useGo();
  if (signedIn === false) return <div className="space-y-3"><p>Sign in or join with the email address that received the invitation.</p><div className="flex gap-3"><Link className="btn btn-main" href={`/sign-in?next=/invitations/${token}`}>Sign in</Link><Link className="btn btn-line" href={`/sign-up?next=/invitations/${token}`}>Join free</Link></div></div>;
  const answer = async (accept: boolean) => { const r = await api("/invitations/answer", { method: "POST", body: { accept, token } }); await reloadMe(); open(accept ? `/orgs/${r.organisation_id}` : "/account"); };
  return <div className="flex gap-3"><Act className="btn btn-main" run={() => answer(true)}>Join the team</Act><Act run={() => answer(false)}>No, thank you</Act></div>;
}
