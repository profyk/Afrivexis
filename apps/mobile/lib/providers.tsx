import * as Linking from "expo-linking";
import * as WebBrowser from "expo-web-browser";
import { router } from "expo-router";
import { useEffect, useState } from "react";
import { ApiError } from "@afrivexis/shared";
import { SUPABASE_KEY, SUPABASE_URL } from "./env";
import { demo, supabase } from "./supabase";
import { Act, Btn, Form, P } from "./ui";

type Provider = "google" | "apple";
/** "Continue with Google" and "Continue with Apple". The sign-in service says which of them are switched on, so turning one on needs no new version of the app. */
export function Providers({ done }: { done: () => void }) {
  const [on, set] = useState<Provider[]>([]);
  useEffect(() => { if (demo) return; fetch(`${SUPABASE_URL}/auth/v1/settings`, { headers: { apikey: SUPABASE_KEY } }).then((r) => r.json()).then((s) => set((["google", "apple"] as const).filter((p) => s.external?.[p]))).catch(() => {}); }, []);
  if (!on.length) return null;
  async function go(provider: Provider) {
    const fail = () => { throw new ApiError(400, "sign_in", "That did not work. Try again, or use your email."); };
    const redirectTo = Linking.createURL("/sign-in"), { data, error } = await supabase.auth.signInWithOAuth({ provider, options: { redirectTo, skipBrowserRedirect: true } });
    if (error || !data.url) return fail();
    const back = await WebBrowser.openAuthSessionAsync(data.url, redirectTo);
    if (back.type !== "success") return; // the person closed the window
    const code = Linking.parse(back.url).queryParams?.code;
    if (typeof code !== "string" || (await supabase.auth.exchangeCodeForSession(code)).error) return fail();
    done();
  }
  return <>{on.map((p) => <Act key={p} run={() => go(p)}>{`Continue with ${p === "google" ? "Google" : "Apple"}`}</Act>)}<P soft>Or use your email.</P></>;
}
/** The six-digit code from the email. The account opens only after this. */
export function EmailCode({ email, done }: { email: string; done: () => void }) {
  return <><P>{demo ? `The real app sends a six-digit code to ${email}. Here any six digits will do.` : `We sent a six-digit code to ${email}. It works for one hour. Look in your spam folder too.`}</P>
    <Form fields={[{ name: "code", label: "Code from the email", kind: "number", required: true, max: 6 }]} submit="Confirm my email" send={async (v) => { const { error } = await supabase.auth.verifyOtp({ email, token: String(v.code).padStart(6, "0"), type: "email" }); if (error) throw new ApiError(400, "code", "That code is not right, or it is too old. Use the newest email."); done(); }} />
    <Act small done="A new code is on its way." run={async () => { const { error } = await supabase.auth.resend({ type: "signup", email }); if (error) throw new ApiError(400, "code", "We could not send it. Wait a minute and try again."); }}>Send a new code</Act><Btn small onPress={() => router.replace("/sign-in")}>I already have an account</Btn></>;
}
