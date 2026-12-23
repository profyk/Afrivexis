import { useCallback, useEffect, useState } from "react";
import { Linking, View } from "react-native";
import { ApiError, day, device, moment, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { supabase } from "@/lib/supabase";
import { Act, Badge, Btn, Form, From, H2, P, Screen } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Security() {
  const { s } = useTheme();
  const { api } = useApp(), sessions = useLoad<Row[]>("/me/sessions"), [on, setOn] = useState<{ id: string; created_at: string }[] | null>(null), [setup, setSetup] = useState<{ id: string; secret: string; uri: string } | null>(null), a = supabase.auth;
  const load = useCallback(() => supabase.auth.mfa.listFactors().then(({ data }) => setOn(data?.totp ?? [])), []);
  useEffect(() => { void load(); }, [load]);
  return <Screen title="Security" from={sessions}><H2>Two-step sign-in</H2><P>A code from an authenticator app protects your account, even when someone knows your password.</P>
    {on?.map((f) => <View key={f.id} style={s.row}><Badge tone="good">On</Badge><P soft>{`Since ${day(f.created_at)}`}</P><Act small kind="bad" confirm={{ title: "Turn off two-step sign-in?", yes: "Turn off" }} run={async () => { const { error } = await a.mfa.unenroll({ factorId: f.id }); if (error) throw error; await a.refreshSession(); await load(); }}>Turn off</Act></View>)}
    {on?.length === 0 && !setup && <Act kind="main" run={async () => { for (const f of (await a.mfa.listFactors()).data?.all ?? []) if (f.status !== "verified") await a.mfa.unenroll({ factorId: f.id }); const { data, error } = await a.mfa.enroll({ factorType: "totp", friendlyName: `Phone ${new Date().toISOString().slice(0, 16)}`, issuer: "Afrivexis" }); if (error || !data) throw error; setSetup({ id: data.id, secret: data.totp.secret, uri: data.totp.uri }); }}>Set it up</Act>}
    {setup && <><Btn kind="main" onPress={() => Linking.openURL(setup.uri).catch(() => {})}>Add to my authenticator app</Btn><P>Or type this key into the app:</P><P bold>{setup.secret.replace(/(.{4})/g, "$1 ")}</P><Form submit="Turn on" fields={[{ name: "code", label: "Code from the app", kind: "number", required: true }]} send={async (v) => { const { error } = await a.mfa.challengeAndVerify({ factorId: setup.id, code: String(v.code).padStart(6, "0") }); if (error) throw new ApiError(400, "code", "That code did not work. Use the newest one."); setSetup(null); await load(); }} done="Two-step sign-in is on." /></>}
    <H2>Where you are signed in</H2><From from={sessions}>{(d) => <>{d.map((x) => <View key={x.id} style={s.item}><P>{device(x.user_agent)}</P><P soft>{`Last used ${moment(x.last_used)}`}</P>{x.current ? <Badge tone="info">This phone</Badge> : <Act small run={async () => { await api(`/me/sessions/${x.id}`, { method: "DELETE" }); sessions.reload(); }}>Sign it out</Act>}</View>)}</>}</From></Screen>;
}
