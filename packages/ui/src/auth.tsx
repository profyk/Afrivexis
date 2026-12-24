"use client";
import Link, { useGo } from "./link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { AFRICAN_COUNTRIES, type Row } from "@afrivexis/shared";
import { BASE, START } from "./lib/places";
import { secondStep, supabase } from "./lib/supabase";
import { Act, useApp } from "./client";
import { Topics } from "./feed-settings";
import { Form } from "./form";
import { CONNECTED } from "./lib/env";
import { EmailCode } from "./code";
import { CountryPick } from "./country";
import { GetApp } from "./get-app";
import { Password } from "./password";
import { Providers } from "./providers";
import { MERCHANT_STEPS, Steps } from "./steps";
import { Note } from "./ui";

export const MIN = 12;
/** Only pages of this site, so a link cannot send anyone elsewhere after signing in. */
export const safeNext = (n: string | null, start: string) => n && /^\/[a-z]/i.test(n) && !n.includes("\\") ? n : start;
/** Loads the page fresh. Pages that were fetched while nobody was signed in would send the person back to the sign-in form. */
const arrive = (path: string) => window.location.replace(path);
const say = (m: string) => /invalid login/i.test(m) ? "The email or password is not right." : /rate|too many/i.test(m) ? "Too many tries. Wait a few minutes." : /pwned|weak|leaked/i.test(m) ? "This password is easy to guess or was leaked before. Choose another." : m;

export const AuthBox = ({ title, intro, children }: { title: string; intro?: ReactNode; children: ReactNode }) => <div className="wrap max-w-lg py-10"><h1>{title}</h1>{intro && <div className="mt-2 text-soft">{intro}</div>}<div className="mt-6">{children}</div></div>;
export const Text = ({ label, help, ...p }: React.ComponentProps<"input"> & { label: string; help?: string }) => <div className="space-y-1.5"><label className="block font-semibold" htmlFor={p.id ?? p.name}>{label}</label>{help && <p id={`${p.name}-help`} className="text-[.925rem] text-soft">{help}</p>}{p.type === "password" ? <Password id={p.name} aria-describedby={help ? `${p.name}-help` : undefined} {...p} /> : <input id={p.name} className="field" aria-describedby={help ? `${p.name}-help` : undefined} {...p} />}</div>;
export const Problem = ({ children }: { children?: string }) => children ? <p role="alert" className="rounded-[8px] bg-badbg px-4 py-3 font-semibold text-bad">{children}</p> : null;

/** `join` is off where the page already has its own way to join. */
export function SignIn({ join = true }: { join?: boolean }) {
  const { t, place } = useApp(), next = safeNext(useSearchParams().get("next"), START[place]);
  const [factor, setFactor] = useState<string | null>(null), [problem, setProblem] = useState(""), [busy, setBusy] = useState(false), [email, setEmail] = useState(""), [confirm, setConfirm] = useState(false);
  const go = () => arrive(next);
  useEffect(() => { void secondStep().then(setFactor); }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setBusy(true); setProblem("");
    const f = new FormData(e.currentTarget), a = supabase().auth;
    if (factor) { const { error } = await a.mfa.challengeAndVerify({ factorId: factor, code: String(f.get("code")).trim() }); setBusy(false); return error ? setProblem("That code did not work. Use the newest one.") : go(); }
    const { error } = await a.signInWithPassword({ email: email.trim(), password: String(f.get("password")) });
    if (error && /not confirmed/i.test(error.message)) { await a.resend({ type: "signup", email: email.trim() }); setBusy(false); return setConfirm(true); }
    if (error) { setBusy(false); return setProblem(say(error.message)); }
    const second = await secondStep();
    setBusy(false);
    if (second) setFactor(second); else go();
  }
  if (!CONNECTED) return <div className="space-y-5"><Note title="Sign-in opens soon">Accounts are not switched on yet. This is how the page will look.</Note>{place !== "admin" && <Providers or="or use your email" />}<fieldset disabled className="space-y-5 opacity-70"><Text name="email" type="email" label={t("auth.email")} /><Text name="password" type="password" label={t("auth.password")} /><button type="button" className="btn btn-main w-full">{t("auth.sign_in")}</button></fieldset></div>;
  if (confirm) return <EmailCode email={email.trim()} back={() => setConfirm(false)} done={() => arrive(next === START[place] && place === "site" ? "/welcome" : next)} />;
  return <>{place !== "admin" && !factor && <Providers next={next} or="or use your email" />}<form onSubmit={submit} className="space-y-5"><Problem>{problem}</Problem>
    {factor ? <><Text key="code" name="code" label="Six-digit code" help="Open your authenticator app." inputMode="numeric" autoComplete="one-time-code" required autoFocus /><p className="text-[.95rem] text-soft">Lost your phone? <Link className="link" href="/recover">Use a recovery code</Link>.</p></> : <><Text name="email" type="email" label={t("auth.email")} autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /><Text name="password" type="password" label={t("auth.password")} autoComplete="current-password" required /></>}
    <button className="btn btn-main w-full" disabled={busy}>{busy ? "Checking…" : factor ? "Confirm" : t("auth.sign_in")}</button>
    {!factor && <div className="flex flex-wrap justify-between gap-3"><Link className="link" href="/reset-password">I forgot my password</Link>{join && place !== "admin" && <Link className="link" href={`/sign-up${next === START[place] ? "" : `?next=${encodeURIComponent(next)}`}`}>Join free</Link>}</div>}</form></>;
}

export function SignUp() {
  const { meta, place, api } = useApp(), next = useSearchParams().get("next"), merchant = place === "portal";
  const [problem, setProblem] = useState(""), [busy, setBusy] = useState(false), [sent, setSent] = useState("");
  const to = next ? safeNext(next, START[place]) : merchant ? "/orgs/new" : undefined, ask = `?next=${encodeURIComponent(to ?? "")}`;
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setProblem("");
    const f = new FormData(e.currentTarget), password = String(f.get("password"));
    if (password.length < MIN) return setProblem(`Use at least ${MIN} characters. Three or four random words work well.`);
    setBusy(true);
    const email = String(f.get("email")).trim();
    const { error } = await supabase().auth.signUp({ email, password, options: { emailRedirectTo: location.origin, data: { display_name: String(f.get("name")).trim(), country: f.get("country"), adult: f.get("adult") === "on", accepted_terms: meta.legal_versions.terms, marketing: f.get("marketing") === "on" } } });
    setBusy(false);
    if (error) return setProblem(say(error.message));
    setSent(email);
  }
  const top = merchant && <Steps names={MERCHANT_STEPS} at={sent ? 1 : 0} />;
  // The first visit with a confirmed email makes the account, so ask for it before moving on.
  if (sent) return <>{top}<EmailCode email={sent} back={() => setSent("")} done={async () => { await api("/me").catch(() => {}); arrive(to ?? "/welcome"); }} /></>;
  const shut = meta.countries.filter((c: Row) => c.status === "paused").map((c: Row) => c.code), box = "mt-1 size-5 shrink-0 accent-tick";
  return <>{top}{!CONNECTED && <div className="mb-5"><Note title="Joining opens soon">Accounts are not switched on yet. This is how the page will look.</Note></div>}<Providers next={to} or="or use your email" />
    <form onSubmit={submit} className="space-y-5"><fieldset disabled={!CONNECTED} className="space-y-5"><Problem>{problem}</Problem><Text name="name" label="Your name" autoComplete="name" required minLength={2} maxLength={120} /><Text name="email" type="email" label="Email" help="We send a six-digit code to this address." autoComplete="email" required /><Text name="password" type="password" label="Password" autoComplete="new-password" required minLength={MIN} help={`At least ${MIN} characters. Three or four random words work well.`} />
    <div className="space-y-1.5"><label htmlFor="country" className="block font-semibold">Country</label><p id="country-help" className="text-[.925rem] text-soft">{merchant ? "Where you live. You choose the country of your business in the next steps." : "Where you live."}</p><CountryPick id="country" name="country" required autoComplete="country-name" aria-describedby="country-help" options={[...AFRICAN_COUNTRIES().filter((c) => !shut.includes(c.value)), ...(meta.seller_countries ?? []).map((c: Row) => ({ value: c.code, label: c.name, group: "Outside Africa, to sell to Africa" }))]} /></div>
    <label className="flex gap-3"><input type="checkbox" name="adult" required className={box} />I am 18 or older</label>
    <label className="flex gap-3"><input type="checkbox" name="terms" required className={box} /><span>I accept the <Link className="link" href="/legal/terms" target="_blank">terms of use</Link> and have read the <Link className="link" href="/legal/privacy" target="_blank">privacy notice</Link></span></label>
    <label className="flex gap-3"><input type="checkbox" name="marketing" className={box} />Send me news from Afrivexis now and then (optional)</label>
    <button className="btn btn-main w-full" disabled={busy}>{busy ? "Creating your account…" : merchant ? "Next: confirm your email" : "Join free"}</button></fieldset>
    <p>Already a member? <Link className="link" href={`/sign-in${to ? ask : ""}`}>Sign in</Link>{merchant && <>. Only want to search and learn? <a className="link" href={`${BASE.site}/sign-up`}>Join on the website</a></>}</p></form></>;
}

/** Back from Google or Apple. The sign-in service has already confirmed the email address. */
export function Returned() {
  const { api, place } = useApp(), [problem, setProblem] = useState(false);
  useEffect(() => { void (async () => {
    const a = supabase().auth, { data } = await a.getSession();
    if (!data.session) return setProblem(true);
    let next = START[place]; try { next = safeNext(sessionStorage.getItem("next"), next); } catch { /* storage can be switched off */ }
    if (await secondStep()) return arrive(`/sign-in?next=${encodeURIComponent(next)}`);
    try { await api("/me"); } catch { return arrive("/welcome"); } // someone new still has to give their age and accept the terms
    sessionStorage.removeItem("next"); arrive(next);
  })(); }, [api, place]);
  return problem ? <Note tone="bad" title="You are not signed in yet">Nothing was changed. <Link className="link" href="/sign-in">Try again</Link>, or use your email and password.</Note> : <div className="skeleton h-14" />;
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
    arrive(kind === "email" || kind === "signup" ? "/welcome" : START[place]);
  }}>{kind === "recovery" ? "Choose a new password" : "Confirm my email"}</Act>{problem && <p><Link className="link" href="/sign-in">Sign in</Link> or <Link className="link" href="/reset-password">reset your password</Link></p>}</div>;
}

/** After the link in the email. With two-step sign-in on, the email alone is not enough to change the password. */
function NewPassword() {
  const { place } = useApp(), router = useRouter(), [factor, setFactor] = useState<string | null>(), [problem, setProblem] = useState(""), [busy, setBusy] = useState(false);
  useEffect(() => { void secondStep().then(setFactor); }, []);
  async function save(f: FormData) {
    const a = supabase().auth, password = String(f.get("password"));
    if (password.length < MIN) return setProblem(`Use at least ${MIN} characters.`);
    if (factor) { const { error } = await a.mfa.challengeAndVerify({ factorId: factor, code: String(f.get("code")).trim() }); if (error) return setProblem("That code did not work. Use the newest one."); setFactor(null); }
    const { error } = await a.updateUser({ password });
    if (error) return setProblem(say(error.message));
    await a.signOut({ scope: "others" }); router.replace(START[place]);
  }
  if (factor === undefined) return <div className="skeleton h-40" />;
  return <form className="space-y-5" onSubmit={async (e) => { e.preventDefault(); const f = new FormData(e.currentTarget); setBusy(true); setProblem(""); await save(f); setBusy(false); }}><Problem>{problem}</Problem><Text name="password" type="password" label="New password" autoComplete="new-password" required help={`At least ${MIN} characters. Other devices will be signed out.`} />
    {factor && <><Text name="code" label="Six-digit code" help="Open your authenticator app." inputMode="numeric" autoComplete="one-time-code" required /><p className="text-[.95rem] text-soft">Lost your phone? <Link className="link" href="/recover">Use a recovery code</Link>, then ask for a new link.</p></>}
    <button className="btn btn-main w-full" disabled={busy}>Save new password</button></form>;
}

export function ResetPassword() {
  const step = useSearchParams().get("step"), [sent, setSent] = useState(false);
  if (step === "new") return <NewPassword />;
  if (sent) return <Note tone="good" title="Check your email">If an account uses that address, a link is on its way. It works for one hour.</Note>;
  return <form className="space-y-5" onSubmit={async (e) => { e.preventDefault(); await supabase().auth.resetPasswordForEmail(String(new FormData(e.currentTarget).get("email")).trim(), { redirectTo: location.origin }); setSent(true); }}><Text name="email" type="email" label="Email" autoComplete="email" required /><button className="btn btn-main w-full">Send me a link</button></form>;
}

/** The last step of joining: what a Google or Apple account does not tell us, then interests, then the phone app. Merchants go on to their business instead. */
export function Welcome({ fields }: { fields: Row }) {
  const { api, me, signedIn, meta, place, reloadMe } = useApp(), router = useRouter(), open = useGo(), step = useSearchParams().get("step"), [who, setWho] = useState<Row | null>(null), merchant = place === "portal";
  useEffect(() => { if (signedIn) void supabase().auth.getUser().then(({ data }: { data: { user: Row | null } }) => setWho(data.user?.user_metadata ?? {})); }, [signedIn]);
  const next = () => { let n: string | null = null; try { n = sessionStorage.getItem("next"); sessionStorage.removeItem("next"); } catch { /* storage can be switched off */ } return safeNext(n, merchant ? "/orgs/new" : START[place]); };
  if (signedIn === false) return <AuthBox title="Welcome to Afrivexis"><Link className="btn btn-main" href="/sign-in">Sign in</Link></AuthBox>;
  if (!me && !who) return <AuthBox title="Welcome to Afrivexis"><div className="skeleton h-40" /></AuthBox>;
  if (!me) return <AuthBox title="Almost there" intro="A few things we have to ask everyone.">{merchant && <Steps names={MERCHANT_STEPS} at={0} />}<Form oneColumn submit="Finish joining" start={{ display_name: who?.full_name ?? who?.name ?? who?.display_name }} fields={[{ name: "display_name", label: "Your name", required: true }, { name: "country", label: "Country", kind: "country", world: true, joining: true, required: true, help: "Where you live." }, { name: "adult", label: "I am 18 or older", kind: "check" }, { name: "accept_terms", label: "I accept the terms of use and have read the privacy notice", kind: "check" }, { name: "marketing", label: "Send me news from Afrivexis now and then (optional)", kind: "check" }]} extra={<><Link className="link" href="/legal/terms" target="_blank">Terms</Link><Link className="link" href="/legal/privacy" target="_blank">Privacy</Link></>} send={async (v) => { await api("/me/complete", { method: "POST", body: { ...v, adult: !!v.adult, accept_terms: !!v.accept_terms } }); if (merchant) return arrive(next()); await reloadMe(); }} /></AuthBox>;
  if (step === "app") { const starter = meta.features.impact && me.profile.labels?.includes("entrepreneur"); return <AuthBox title={`You are in, ${me.display_name.split(" ")[0]}`} intro="Take Afrivexis with you on your phone. The same email and password work there."><GetApp fields={fields} /><div className="mt-8 flex flex-wrap gap-3"><button type="button" className="btn btn-main" onClick={() => open(starter ? "/impact" : next())}>{starter ? "Start my business plan" : "Go to my account"}</button><Link className="btn btn-line" href="/opportunities">See opportunities</Link></div></AuthBox>; }
  if (step === "topics") { const on = () => merchant ? open(START.portal) : router.push("/welcome?step=app"); return <AuthBox title="Choose your topics" intro="These come first in your news feed. Choose as many as you like, and change them whenever you like."><Topics submit="Save my topics" extra={<Link className="link" href={merchant ? START.portal : "/welcome?step=app"}>Skip for now</Link>} after={on} /></AuthBox>; }
  return <AuthBox title="What are you looking for?" intro="A few answers help us show what fits you. You can change them later."><Form oneColumn submit="Show me what fits" extra={<Link className="link" href={meta.features.feed ? "/welcome?step=topics" : merchant ? START.portal : "/welcome?step=app"}>Skip for now</Link>} start={{ labels: me.profile.labels, sectors: me.sectors, country_code: me.profile.country_code, region_id: me.profile.region_id }} fields={[{ name: "labels", label: "What describes you?", kind: "many", options: [["entrepreneur", "Entrepreneur"], ["student", "Student"], ["job_seeker", "Looking for work"], ["sme", "Small business owner"], ["informal_business", "Informal business"], ["farmer", "Farmer"], ["investor", "Investor"], ["government", "Government official"], ["ngo", "NGO worker"]].map(([value, label]) => ({ value, label })) }, { name: "sectors", label: "Sectors you care about", kind: "sectors" }, { name: "region_id", label: "Province or region", kind: "region" }]}
    send={async (v) => { await api("/me", { method: "PATCH", body: { ...v, onboarded: true } }); await reloadMe(); if (meta.features.feed) router.push("/welcome?step=topics"); else if (merchant) open(START.portal); else router.push("/welcome?step=app"); }} /></AuthBox>;
}

export function Invitation({ token }: { token: string }) {
  const { api, signedIn, reloadMe } = useApp(), open = useGo();
  if (signedIn === false) return <div className="space-y-3"><p>Sign in or join with the email address that received the invitation.</p><div className="flex gap-3"><Link className="btn btn-main" href={`/sign-in?next=/invitations/${token}`}>Sign in</Link><Link className="btn btn-line" href={`/sign-up?next=/invitations/${token}`}>Join free</Link></div></div>;
  const answer = async (accept: boolean) => { const r = await api("/invitations/answer", { method: "POST", body: { accept, token } }); await reloadMe(); open(accept ? `/orgs/${r.organisation_id}` : "/account"); };
  return <div className="flex gap-3"><Act className="btn btn-main" run={() => answer(true)}>Join the team</Act><Act run={() => answer(false)}>No, thank you</Act></div>;
}
