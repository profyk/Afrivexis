import { router } from "expo-router";
import { useEffect, useState } from "react";
import { EmailCode, Providers } from "@/lib/providers";
import { demo, supabase } from "@/lib/supabase";
import { Btn, Form, H1, Note, P, Screen, web } from "@/lib/ui";
import { ApiError } from "@afrivexis/shared";
export default function SignIn() {
  const [factor, setFactor] = useState<string | null>(null), [confirm, setConfirm] = useState(""), a = supabase.auth;
  const second = async () => { const { data } = await supabase.auth.mfa.getAuthenticatorAssuranceLevel(); return data?.nextLevel === "aal2" && data.currentLevel !== "aal2" ? (await supabase.auth.mfa.listFactors()).data?.totp[0]?.id ?? null : null; };
  useEffect(() => { void second().then(setFactor); }, []);
  const fail = (m: string) => { throw new ApiError(400, "sign_in", m); }, home = () => router.dismissTo("/");
  if (confirm) return <Screen title="Sign in"><H1>Confirm your email</H1><EmailCode email={confirm} done={home} /></Screen>;
  return <Screen title="Sign in"><H1>{factor ? "Enter your code" : "Welcome back"}</H1>{factor ? <Form key="code" fields={[{ name: "code", label: "Six-digit code", kind: "number", required: true, help: "Open your authenticator app." }]} submit="Confirm" send={async (v) => { const { error } = await a.mfa.challengeAndVerify({ factorId: factor, code: String(v.code).padStart(6, "0") }); if (error) fail("That code did not work. Use the newest one."); home(); }} />
    : <>{demo && <Note title="Try it with the made-up account">Press Sign in. Please do not type a password you really use.</Note>}<Providers done={async () => { const f = await second(); if (f) setFactor(f); else home(); }} /><Form key="password" start={demo?.demoLogin()} fields={[{ name: "email", label: "Email", kind: "email", required: true }, { name: "password", label: "Password", kind: "password", required: true }]} submit="Sign in" send={async (v) => { const { error } = await a.signInWithPassword({ email: v.email.trim(), password: v.password }); if (error && /confirm/i.test(error.message)) { await a.resend({ type: "signup", email: v.email.trim() }); return setConfirm(v.email.trim()); } if (error) fail(/credentials/i.test(error.message) ? "The email or password is not right." : "We could not sign you in. Please try again."); const f = await second(); if (f) setFactor(f); else home(); }} /><Btn onPress={() => void web("/reset-password")}>I forgot my password</Btn><Btn onPress={() => router.replace("/sign-up")}>Join free</Btn></>}<P soft>Afrivexis never asks for your password by phone, message or email.</P></Screen>;
}
