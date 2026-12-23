"use client";
import { useEffect, useRef, useState } from "react";
import { supabase } from "./lib/supabase";

/** Asks for the six-digit code we sent by email. The account opens only after this. `kind` says which email it came with. */
export function EmailCode({ email, done, back, kind = "signup" }: { email: string; done: () => void; back?: () => void; kind?: "signup" | "again" }) {
  const [value, setValue] = useState(""), [problem, setProblem] = useState(""), [busy, setBusy] = useState(false), [wait, setWait] = useState(30), [note, setNote] = useState(""), box = useRef<HTMLInputElement>(null);
  useEffect(() => { if (!wait) return; const x = setTimeout(() => setWait(wait - 1), 1000); return () => clearTimeout(x); }, [wait]);
  // The form before this one is longer, so start this step from its heading.
  useEffect(() => { window.scrollTo(0, 0); }, []);
  async function check(token: string) {
    setBusy(true); setProblem(""); setNote("");
    const { error } = await supabase().auth.verifyOtp({ email, token, type: "email" });
    if (!error) return done();
    setBusy(false); setValue(""); box.current?.focus();
    setProblem(/rate|too many/i.test(error.message) ? "Too many tries. Wait a few minutes." : "That code is not right, or it is too old. Use the newest email.");
  }
  async function again() {
    setProblem(""); setNote(""); setWait(30);
    const a = supabase().auth, { error } = kind === "signup" ? await a.resend({ type: "signup", email }) : await a.signInWithOtp({ email, options: { shouldCreateUser: false } });
    if (error) setProblem("We could not send it. Wait a minute and try again."); else setNote("A new code is on its way.");
  }
  return <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); if (value.length === 6) void check(value); else setProblem("The code has six digits."); }}>
    <p>We sent a six-digit code to <strong className="break-all">{email}</strong>. It works for one hour.</p>
    {problem && <p role="alert" className="rounded-[8px] bg-badbg px-4 py-3 font-semibold text-bad">{problem}</p>}
    <div className="space-y-1.5"><label htmlFor="email-code" className="block font-semibold">Code from the email</label>
      <input ref={box} id="email-code" name="code" className="field font-head !min-h-16 text-center !text-[1.9rem] font-semibold tabular-nums tracking-[.4em]" inputMode="numeric" autoComplete="one-time-code" autoFocus disabled={busy} value={value}
        onChange={(e) => { const x = e.target.value.replace(/\D/g, "").slice(0, 6); setValue(x); if (x.length === 6 && x !== value) void check(x); }} /></div>
    <button className="btn btn-main w-full" disabled={busy}>{busy ? "Checking…" : "Confirm my email"}</button>
    <div className="flex flex-wrap justify-between gap-3"><button type="button" className="link disabled:no-underline" disabled={!!wait} onClick={again}>{wait ? `Send a new code in ${wait} s` : "Send a new code"}</button>{back && <button type="button" className="link" onClick={back}>Use another email address</button>}</div>
    <p role="status" className="text-[.95rem] text-soft">{note || "Nothing yet? Look in your spam folder. If you already have an account, sign in instead."}</p></form>;
}
