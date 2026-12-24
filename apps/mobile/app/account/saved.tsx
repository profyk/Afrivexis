import { View } from "react-native";
import { router } from "expo-router";
import { opts, type Row } from "@afrivexis/shared";
import { useAct, useApp, useLoad } from "@/lib/app";
import { Act, Btn, Choose, From, H2, OppRow, P, Screen, SignInFirst } from "@/lib/ui";
import { Post } from "@/lib/feed";
import { useTheme } from "@/lib/theme";
export default function Saved() {
  const { s } = useTheme();
  const { api, meta, signedIn } = useApp(), l = useLoad<Row[]>(signedIn ? "/opportunities/saved" : null, true), q = useLoad<Row[]>(signedIn ? "/opportunities/searches" : null), posts = useLoad<Row>(signedIn && meta.features.feed ? "/feed/saved" : null, true), { act } = useAct();
  if (signedIn === false) return <Screen title="Saved"><SignInFirst why="Sign in to see what you saved." /></Screen>;
  return <Screen title="Saved and alerts" from={l}><From from={l}>{(d) => d.length ? <View style={{ gap: 10 }}>{d.map((o) => <OppRow key={o.saved_id} o={o} />)}</View> : <><P soft>Nothing saved yet.</P><Btn kind="main" onPress={() => router.push("/opportunities")}>Find opportunities</Btn></>}</From>
    {!!posts.data?.items.length && <><H2>From the news feed</H2><View style={{ gap: 10 }}>{posts.data.items.map((c: Row) => <Post key={c.key} c={c} />)}</View></>}<H2>Alerts</H2><From from={q}>{(d) => d.length ? <>{d.map((x) => <View key={x.id} style={s.item}><P bold>{x.name}</P><Choose label="How often?" value={x.frequency} options={opts({ instant: "Straight away", daily: "Once a day", weekly: "Once a week", off: "Paused" })} onChange={(frequency) => void act(async () => { await api(`/opportunities/searches/${x.id}`, { method: "PATCH", body: { frequency } }); q.reload(); }, "Saved.")} /><Act small kind="bad" run={async () => { await api(`/opportunities/searches/${x.id}`, { method: "DELETE" }); q.reload(); }}>Remove</Act></View>)}</> : <P soft>Search for something, then press “Tell me about new ones”.</P>}</From></Screen>;
}
