import { Stack } from "expo-router";
import { View } from "react-native";
import { moment, plural } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { Act, Badge, P, Pages, share, Btn } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
import { useState } from "react";
export default function Events() {
  const { s } = useTheme();
  const { api, me } = useApp(), [mine, setMine] = useState<Record<string, boolean>>({});
  return <><Stack.Screen options={{ title: "Events" }} /><Pages path="/events" empty="No events are planned yet." row={(e) => { const on = mine[e.id] ?? e.registered; return <View style={s.item}><P bold>{e.title}</P><P soft>{[moment(e.starts_at, e.timezone), e.location ?? "Online", e.host].filter(Boolean).join(", ")}</P><P lines={4}>{e.description}</P><View style={s.row}>{on && <Badge tone="good">You have a place</Badge>}{e.capacity && <Badge>{plural(e.capacity, "place")}</Badge>}</View><View style={s.row}>{me && <Act small kind={on ? "line" : "main"} done={on ? "Your place is free again." : "You have a place."} run={async () => { await api(`/events/${e.id}/registration`, { method: on ? "DELETE" : "PUT" }); setMine({ ...mine, [e.id]: !on }); }}>{on ? "Give up my place" : "Join"}</Act>}<Btn small onPress={() => void share(e.title, `/events/${e.id}`)}>Share</Btn></View></View>; }} /></>;
}
