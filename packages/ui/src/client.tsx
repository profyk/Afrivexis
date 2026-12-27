"use client";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ApiError, makeApi, translator, type Api, type ApiOptions, type Key, type Row, type T } from "@afrivexis/shared";
import { EmailCode } from "./code";
import { API } from "./lib/env";
import { BASE, type Place } from "./lib/places";
import { supabase } from "./lib/supabase";

type Ctx = { place: Place; api: Api; me: Row | null; signedIn: boolean | null; /** A signed-in member, known from the first moment. Not for an admin account, which has the admin panel. */ inside: boolean; meta: Row; t: T; low: boolean; reloadMe: () => Promise<void>; say: (text: string, bad?: boolean) => void };
const Context = createContext<Ctx | null>(null);
export const useApp = () => { const c = useContext(Context); if (!c) throw new Error("App provider is missing"); return c; };

export function AppProvider({ children, place, meta, lang, fixes, low, inside: start = false }: { children: ReactNode; inside?: boolean; place: Place; meta: Row; lang: string; fixes: Record<string, string>; low: boolean }) {
  const [me, setMe] = useState<Row | null>(null);
  const [signedIn, setSignedIn] = useState<boolean | null>(null);
  const [again, tryAgain] = useState(0); // a lost connection or a server that restarts must not look like being signed out
  const [liveMeta, setMeta] = useState(meta);
  const [toast, setToast] = useState<{ text: string; bad?: boolean } | null>(null);
  const [asking, setAsking] = useState<((ok: boolean) => void) | null>(null);
  const api = useMemo(() => {
    const plain = makeApi(API, async () => (await supabase().auth.getSession()).data.session?.access_token ?? null);
    let waiting: Promise<boolean> | null = null;
    // Sensitive actions ask for the password or code again, then carry on by themselves.
    return (async (path: string, options?: ApiOptions) => {
      try { return await plain(path, options); } catch (e) {
        if (!(e instanceof ApiError) || e.code !== "confirm_sign_in") throw e;
        waiting ??= new Promise<boolean>((done) => setAsking(() => done)).finally(() => { waiting = null; }); // several requests share one question
        if (!await waiting) throw e;
        return plain(path, options);
      }
    }) as Api;
  }, []);
  const t = useMemo(() => translator(lang, fixes), [lang, fixes]);
  const say = useCallback((text: string, bad?: boolean) => setToast({ text, bad }), []);
  const reloadMe = useCallback(async () => {
    try {
      const m = await api("/me");
      setMe(m);
      if (m.staff) setMeta(await api("/meta")); // staff can try features before the public sees them
    } catch (e) {
      if (e instanceof ApiError && (!e.status || e.status >= 500)) return tryAgain((n) => n + 1);
      const code = e instanceof ApiError ? e.code : "", at = location.pathname;
      if (code === "finish_sign_up" && at !== "/welcome") location.assign(place === "admin" ? `${BASE.site}/welcome` : "/welcome");
      if (code === "two_step_required" && !/^\/(sign-in|recover|reset-password|auth)(\/|$)/.test(at)) location.assign(`/sign-in?next=${encodeURIComponent(at + location.search)}`);
      if (code === "sign_in_required") await supabase().auth.signOut({ scope: "local" }); // ended from another device
      setMe(null);
    }
  }, [api, place]);

  useEffect(() => {
    const { data } = supabase().auth.onAuthStateChange((event: string, session: unknown) => {
      setSignedIn(!!session);
      if (!session) setMe(null);
      else if (["INITIAL_SESSION", "SIGNED_IN", "MFA_CHALLENGE_VERIFIED", "USER_UPDATED"].includes(event)) setTimeout(reloadMe, 0);
    });
    return () => data.subscription.unsubscribe();
  }, [reloadMe]);
  useEffect(() => { if (!again) return; const x = setTimeout(reloadMe, Math.min(60_000, 3000 * 2 ** Math.min(again, 5))); return () => clearTimeout(x); }, [again, reloadMe]);
  useEffect(() => { if (!toast) return; const x = setTimeout(() => setToast(null), toast.bad ? 9000 : 4500); return () => clearTimeout(x); }, [toast]);

  const value = useMemo(() => ({ place, api, me, signedIn, inside: (signedIn ?? start) && (place === "admin" || me?.account_kind !== "staff"), meta: liveMeta, t, low, reloadMe, say }), [place, api, me, signedIn, start, liveMeta, t, low, reloadMe, say]);
  return <Context.Provider value={value}>{children}
    <Modal open={!!asking} onClose={() => { asking?.(false); setAsking(null); }} title="Please confirm it is you"><Reauth email={me?.email} done={() => { asking?.(true); setAsking(null); }} /></Modal>
    <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-4 z-50 flex justify-center px-4">
      {toast && <div className={`pointer-events-auto flex max-w-lg items-center gap-4 rounded-[10px] px-4 py-3 font-medium text-white shadow-xl ${toast.bad ? "bg-[#a81f2d]" : "bg-navy"}`}><span>{toast.text}</span><button type="button" className="underline" onClick={() => setToast(null)}>Close</button></div>}
    </div>
  </Context.Provider>;
}

/** Loads one address and keeps it fresh after a change. */
export function useLoad<T = Row>(path: string | null) {
  const { api, signedIn } = useApp();
  const [s, set] = useState<{ path: string | null; data?: T; error?: ApiError }>({ path: null });
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    if (!path || signedIn === null) return;
    const c = new AbortController();
    api<T>(path, { signal: c.signal }).then((data) => set({ path, data }), (error) => { if (!c.signal.aborted) set((old) => ({ path, data: old.path === path ? old.data : undefined, error })); });
    return () => c.abort();
  }, [api, path, signedIn, turn]);
  const reload = useCallback(() => setTurn((x) => x + 1), []);
  const here = s.path === path;
  return { data: here ? s.data : undefined, error: here ? s.error : undefined, loading: !here, reload };
}

/** Runs one action, shows what happened, and stops double presses. */
export function useAct() {
  const { say } = useApp();
  const [busy, setBusy] = useState(false);
  const act = useCallback(async (work: () => Promise<unknown>, done?: string) => {
    setBusy(true);
    try { await work(); if (done) say(done); return true; } catch (e) { say(e instanceof ApiError ? Object.values(e.fields)[0] ?? e.message : "Something went wrong. Please try again.", true); return false; } finally { setBusy(false); }
  }, [say]);
  return { act, busy };
}
export function Act({ run, done, children, className = "btn btn-line", confirm }: { run: () => Promise<unknown>; done?: string; children: ReactNode; className?: string; confirm?: { title: string; text?: string; yes: string } }) {
  const { act, busy } = useAct();
  const [asking, ask] = useState(false);
  return <><button type="button" className={className} disabled={busy} onClick={() => confirm ? ask(true) : act(run, done)}>{busy ? "Working…" : children}</button>
    {confirm && <Modal open={asking} onClose={() => ask(false)} title={confirm.title}>{confirm.text && <p>{confirm.text}</p>}<div className="mt-5 flex flex-wrap gap-2"><button type="button" className="btn btn-bad" disabled={busy} onClick={async () => { if (await act(run, done)) ask(false); }}>{confirm.yes}</button><button type="button" className="btn btn-line" onClick={() => ask(false)}>Go back</button></div></Modal>}</>;
}

export function Modal({ open, onClose, title, children, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (open && !d?.open) d?.showModal(); if (!open && d?.open) d.close(); }, [open]);
  return <dialog ref={ref} aria-label={title} onClose={onClose} onCancel={onClose} className={`max-h-[92dvh] w-[calc(100%-1.5rem)] overflow-y-auto rounded-[14px] bg-surface p-5 text-ink ${wide ? "max-w-3xl" : "max-w-lg"}`}>
    {open && <><div className="mb-4 flex items-start justify-between gap-4"><h2>{title}</h2><button type="button" className="link shrink-0" onClick={onClose}>Close</button></div>{children}</>}
  </dialog>;
}
function Reauth({ email, done }: { email?: string; done: () => void }) {
  const [factor, setFactor] = useState<string | null>(), [value, setValue] = useState(""), [problem, setProblem] = useState(""), [busy, setBusy] = useState(false);
  // Someone who joined with Google or Apple has no password, so we send them a code instead.
  const [mail, setMail] = useState("");
  useEffect(() => { const a = supabase().auth; a.getUser().then(({ data }: { data: { user: Row | null } }) => { const u = data.user; if (u?.email && !u.identities?.some((i: Row) => i.provider === "email")) setMail(u.email); }); }, []);
  useEffect(() => { supabase().auth.mfa.listFactors().then(({ data }: { data: { totp: { id: string }[] } | null }) => setFactor(data?.totp[0]?.id ?? null)); }, []);
  const [sent, setSent] = useState(false);
  if (factor === undefined) return <Loading rows={1} />;
  if (mail && !factor) return sent ? <EmailCode kind="again" email={mail} done={done} /> : <div className="space-y-4"><p>We will send a six-digit code to {mail}.</p>{problem && <p role="alert" className="font-semibold text-bad">{problem}</p>}<button type="button" className="btn btn-main" disabled={busy} onClick={async () => { setBusy(true); const { error } = await supabase().auth.signInWithOtp({ email: mail, options: { shouldCreateUser: false } }); setBusy(false); if (error) setProblem("We could not send it. Wait a minute and try again."); else setSent(true); }}>Send me a code</button></div>;
  return <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); setBusy(true); const a = supabase().auth; const { error } = factor ? await a.mfa.challengeAndVerify({ factorId: factor, code: value.trim() }) : await a.signInWithPassword({ email: email ?? (await a.getUser()).data.user?.email ?? "", password: value }); setBusy(false); if (error) setProblem(factor ? "That code did not work. Use the newest one." : "That password is not right."); else done(); }}>
    <label htmlFor="again" className="block font-semibold">{factor ? "Six-digit code from your authenticator app" : "Your password"}</label><input id="again" className="field" autoFocus required type={factor ? "text" : "password"} inputMode={factor ? "numeric" : undefined} autoComplete={factor ? "one-time-code" : "current-password"} value={value} onChange={(e) => setValue(e.target.value)} />{problem && <p role="alert" className="font-semibold text-bad">{problem}</p>}<button className="btn btn-main" disabled={busy}>Confirm</button></form>;
}
export function Loading({ rows = 4 }: { rows?: number }) { return <div role="status" aria-label="Loading" className="space-y-3">{Array.from({ length: rows }, (_, i) => <div key={i} className="skeleton h-14" />)}</div>; }
/** Loading, problem or content, always one of the three. */
export function View<T>({ from, children, rows }: { from: { data?: T; error?: ApiError; loading: boolean; reload: () => void }; children: (d: T) => ReactNode; rows?: number }) {
  const { t } = useApp();
  if (from.data !== undefined) return <>{children(from.data)}</>;
  if (from.error) return <div role="alert" className="rounded-[10px] bg-badbg px-4 py-4 text-bad"><p className="font-semibold">{from.error.message}</p>{from.error.requestId && <p className="mt-1 text-[.875rem]">Reference: {from.error.requestId}</p>}<button type="button" className="btn btn-line btn-small mt-3" onClick={from.reload}>{t("act.try_again")}</button></div>;
  return <Loading rows={rows} />;
}
export const Words = ({ k }: { k: Key }) => <>{useApp().t(k)}</>;
