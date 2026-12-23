import { router } from "expo-router";
import { useState } from "react";
import { ApiError, type Row } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { SITE } from "@/lib/env";
import { EmailCode, Providers } from "@/lib/providers";
import { demo, supabase } from "@/lib/supabase";
import { Btn, Form, H1, Note, P, Screen, web } from "@/lib/ui";
export default function SignUp() {
  const { meta } = useApp(), [sent, setSent] = useState(""), stop = (m: string) => { throw new ApiError(400, "sign_up", m); };
  if (sent) return <Screen title="Join free"><H1>Confirm your email</H1><EmailCode email={sent} done={() => router.dismissTo("/")} /></Screen>;
  return <Screen title="Join free"><H1>Join free</H1>{demo && <Note title="This stays on your phone">Nothing is sent. Please do not type a password you really use.</Note>}<Providers done={() => router.dismissTo("/")} /><Form start={{ country: "ZA" }} submit="Join free" fields={[{ name: "name", label: "Your name", required: true, max: 120 }, { name: "email", label: "Email", kind: "email", required: true }, { name: "password", label: "Password", kind: "password", required: true, help: "At least 12 characters. Three or four random words work well." }, { name: "country", label: "Country", kind: "select", required: true, options: meta.countries.filter((c: Row) => ["active", "live"].includes(c.status)).map((c: Row) => ({ value: c.code, label: c.name })) }, { name: "adult", label: "I am 18 or older", kind: "check" }, { name: "terms", label: "I accept the terms of use and have read the privacy notice", kind: "check" }, { name: "marketing", label: "Send me news from Afrivexis now and then (optional)", kind: "check" }]}
    send={async (v) => { if (v.password.length < 12) stop("Use at least 12 characters."); if (!v.adult) stop("You must be 18 or older to join."); if (!v.terms) stop("Please read and accept the terms of use first."); const { error } = await supabase.auth.signUp({ email: v.email.trim(), password: v.password, options: { emailRedirectTo: SITE, data: { display_name: v.name.trim(), country: v.country, adult: true, accepted_terms: meta.legal_versions.terms, marketing: !!v.marketing } } }); if (error) stop(/password/i.test(error.message) ? "Choose a stronger password." : "We could not create the account. Please try again."); setSent(v.email.trim()); }} />
    <Btn small onPress={() => void web("/legal/terms")}>Read the terms</Btn><Btn small onPress={() => void web("/legal/privacy")}>Read the privacy notice</Btn><P soft>South Africa opens first. More countries follow.</P></Screen>;
}
