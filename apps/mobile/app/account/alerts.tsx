import { View } from "react-native";
import type { Row } from "@afrivexis/shared";
import { useAct, useApp, useLoad } from "@/lib/app";
import { Check, From, P, Screen } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Alerts() {
  const { s } = useTheme();
  const { api, meta } = useApp(), l = useLoad("/me/preferences"), { act } = useAct();
  const save = (c: Row, k: string, on: boolean) => act(async () => { await api("/me/preferences", { method: "PUT", body: { categories: [{ category: c.category, in_app: c.in_app, email: c.email, whatsapp: c.whatsapp, [k]: on }] } }); l.reload(); });
  return <Screen title="What we may tell you about"><P soft>Messages about your account and security are always sent.</P><From from={l}>{(d) => <>{d.categories.filter((c: Row) => !c.locked).map((c: Row) => <View key={c.category} style={s.item}><P bold>{c.label}</P><Check on={c.in_app} onChange={(v) => void save(c, "in_app", v)}>In the app</Check><Check on={c.email} onChange={(v) => void save(c, "email", v)}>By email</Check>{meta.features.whatsapp && <Check on={c.whatsapp} onChange={(v) => void save(c, "whatsapp", v)}>On WhatsApp</Check>}</View>)}<Check on={d.marketing} onChange={(v) => void act(async () => { await api("/me/preferences", { method: "PUT", body: { marketing: v } }); l.reload(); })}>News from Afrivexis now and then</Check></>}</From></Screen>;
}
