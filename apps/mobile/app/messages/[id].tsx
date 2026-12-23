import { useLocalSearchParams, router } from "expo-router";
import { useEffect, useState } from "react";
import { AppState, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { moment, type Row } from "@afrivexis/shared";
import { useAct, useApp, useLoad } from "@/lib/app";
import { others } from "@/lib/people";
import { Act, Btn, From, Note, P, Report, Screen } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Chat() {
  const { C, s } = useTheme();
  const { id } = useLocalSearchParams<{ id: string }>(), { api, me } = useApp(), l = useLoad(`/conversations/${id}`), { act, busy } = useAct(), [text, setText] = useState(""), e = useSafeAreaInsets(), reload = l.reload;
  useEffect(() => { const t = setInterval(() => { if (AppState.currentState === "active") reload(); }, 20000); return () => clearInterval(t); }, [reload]);
  if (!me) return null;
  const other = l.data?.parties.find((p: Row) => p.user_id && p.user_id !== me.id);
  const send = () => act(async () => { await api(`/conversations/${id}/messages`, { method: "POST", body: { body: text.trim() } }); setText(""); reload(); });
  return <Screen title={l.data ? others(l.data, me) : "Messages"} bottom={<View style={{ flexDirection: "row", gap: 8, padding: 12, paddingBottom: 12 + e.bottom, borderTopWidth: 1, borderColor: C.line }}><TextInput accessibilityLabel="Your message" placeholder="Your message" placeholderTextColor={C.hint} multiline maxLength={5000} style={[s.input, { flex: 1, minWidth: 0, maxHeight: 140 }]} value={text} onChangeText={setText} /><Btn kind="main" busy={busy} onPress={() => { if (text.trim()) void send(); }}>Send</Btn></View>}>
    <From from={l}>{(c) => <>{c.messages.map((m: Row) => <View key={m.id} style={{ alignSelf: m.mine ? "flex-end" : "flex-start", maxWidth: "88%", gap: 4 }}><P soft>{`${m.mine ? "You" : m.sender}, ${moment(m.created_at)}`}</P><View style={{ backgroundColor: m.mine ? C.main : C.sky, borderRadius: 10, padding: 12 }}><P style={{ color: m.mine ? C.white : C.ink }}>{m.body}</P></View>{m.warnings.map((w: Row) => <Note key={w.code} tone="warn" title="Be careful">{w.advice}</Note>)}{!m.mine && <Report type="message" id={m.id} />}</View>)}{!c.messages.length && <P soft>Say hello and explain what you are looking for.</P>}
      {other && <Act small kind="bad" confirm={{ title: "Block this person?", text: "You will no longer hear from each other.", yes: "Block" }} done="Blocked." run={async () => { await api(`/people/${other.user_id}/block`, { method: "PUT" }); router.back(); }}>Block this person</Act>}</>}</From></Screen>;
}
