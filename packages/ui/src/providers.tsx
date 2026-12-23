"use client";
import { useEffect, useState } from "react";
import { CONNECTED, SUPABASE_KEY, SUPABASE_URL } from "./lib/env";
import { supabase } from "./lib/supabase";

export type Provider = "google" | "apple";
const LOGO = {
  google: <svg aria-hidden="true" viewBox="0 0 48 48" className="size-5"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" /><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" /><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" /><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" /></svg>,
  apple: <svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor" className="size-5"><path d="M17.05 12.54c-.03-2.7 2.2-4 2.3-4.06-1.25-1.83-3.2-2.08-3.9-2.11-1.66-.17-3.24.98-4.08.98-.84 0-2.14-.96-3.52-.93-1.81.03-3.48 1.05-4.41 2.67-1.88 3.26-.48 8.1 1.35 10.75.9 1.3 1.97 2.75 3.37 2.7 1.35-.06 1.86-.88 3.5-.88 1.62 0 2.09.88 3.52.85 1.45-.03 2.37-1.32 3.26-2.63 1.03-1.5 1.45-2.96 1.47-3.03-.03-.01-2.82-1.08-2.86-4.31zM14.37 4.6c.74-.9 1.25-2.15 1.11-3.4-1.07.04-2.37.71-3.14 1.61-.69.8-1.29 2.07-1.13 3.3 1.2.09 2.42-.61 3.16-1.51z" /></svg>,
};
let asked: Promise<Provider[]> | undefined;
/** Which of the two are switched on. The sign-in service says so itself, so turning one on there needs no new release. */
const ready = () => (asked ??= fetch(`${SUPABASE_URL}/auth/v1/settings`, { headers: { apikey: SUPABASE_KEY } }).then((r) => r.json()).then((s) => (["google", "apple"] as const).filter((p) => s.external?.[p])).catch(() => { asked = undefined; return []; }));

/** "Continue with Google" and "Continue with Apple". They show only where they work. A preview without the backend shows both, switched off. */
export function Providers({ next, or }: { next?: string; or: string }) {
  const [on, set] = useState<Provider[]>(CONNECTED ? [] : ["google", "apple"]), [busy, setBusy] = useState(false), [problem, setProblem] = useState(false);
  useEffect(() => { if (CONNECTED) void ready().then(set); }, []);
  if (!on.length) return null;
  async function go(provider: Provider) {
    setBusy(true); setProblem(false);
    try { if (next) sessionStorage.setItem("next", next); else sessionStorage.removeItem("next"); } catch { /* storage can be switched off */ }
    const { error } = await supabase().auth.signInWithOAuth({ provider, options: { redirectTo: `${location.origin}/auth/callback` } });
    if (error) { setBusy(false); setProblem(true); }
  }
  return <div className="mb-6"><div className={`grid gap-3 ${on.length > 1 ? "sm:grid-cols-2" : ""}`}>{on.map((p) => <button key={p} type="button" disabled={busy || !CONNECTED} onClick={() => go(p)} className="btn btn-line whitespace-nowrap !px-3">{LOGO[p]}Continue with {p === "google" ? "Google" : "Apple"}</button>)}</div>
    {problem && <p role="alert" className="mt-3 font-semibold text-bad">That did not open. Try again, or use your email.</p>}
    <p className="mt-6 flex items-center gap-4 text-[.95rem] text-soft before:h-px before:grow before:bg-line after:h-px after:grow after:bg-line">{or}</p></div>;
}
