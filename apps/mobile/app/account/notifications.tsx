import { Stack } from "expo-router";
import { View } from "react-native";
import { moment } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { Act, Badge, go, P, Pages, Tap } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
import { useState } from "react";
export default function Notifications() {
  const { s } = useTheme();
  const { api, reloadMe } = useApp(), [seen, setSeen] = useState<string[]>([]), [all, setAll] = useState(false), read = async (ids?: string[]) => { await api("/me/notifications/read", { method: "POST", body: { ids: ids ?? null } }); if (ids) setSeen([...seen, ...ids]); else setAll(true); await reloadMe(); };
  return <><Stack.Screen options={{ title: "Notifications" }} /><Pages path="/me/notifications" empty="Nothing new." head={<Act small run={() => read()}>Mark all as read</Act>} row={(n) => <Tap onPress={() => { if (!n.read_at) void read([n.id]).catch(() => {}); if (n.link) go(n.link); }}><View style={s.row}><P bold style={{ flexShrink: 1 }}>{n.title}</P>{!n.read_at && !all && !seen.includes(n.id) && <Badge tone="info">New</Badge>}</View>{n.body && <P>{n.body}</P>}<P soft>{moment(n.created_at)}</P></Tap>} /></>;
}
