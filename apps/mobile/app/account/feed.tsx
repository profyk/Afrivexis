import { router, useLocalSearchParams } from "expo-router";
import { View } from "react-native";
import { FEED_PROMISES, learnedText, topicFields, topicsChosen, topicsFrom, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Act, Btn, Form, From, H1, H2, Note, P, Screen, SignInFirst } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

/** What the feed knows about a person: what they chose, what it learned, and the switch. New members see the first part only. */
export default function FeedChoices() {
  const { api, signedIn, reloadMe } = useApp(), { s } = useTheme(), joining = !!useLocalSearchParams<{ first?: string }>().first, l = useLoad<Row>(signedIn === false ? null : "/feed/settings");
  const save = async (v: Row) => { await api("/feed/settings", { method: "PUT", body: { topics: topicsFrom(v), sectors: v.sectors ?? [] } }); await reloadMe(); if (joining) router.dismissTo("/"); }, forget = (path: string) => async () => { await api(path, { method: "DELETE" }); l.reload(); };
  return <Screen title={joining ? "Choose your topics" : "My news feed"}><H1>{joining ? "Choose your topics" : "My news feed"}</H1><P soft>These come first in your news feed. Choose as many as you like, and change them whenever you like.</P>
    {signedIn === false ? <SignInFirst why="Sign in to choose what you want to see." /> : <From from={l}>{(d: Row) => <><Form submit="Save my topics" done={joining ? undefined : "Saved. Your feed follows in a moment."} start={{ ...topicsChosen(d.topics), sectors: d.sectors }} fields={[...topicFields(d.topics), { name: "sectors", label: "Industries you care about", kind: "sectors" }]} send={save} />
      {joining ? <Btn onPress={() => router.dismissTo("/")}>Skip for now</Btn> : <><Btn onPress={() => router.push("/account/profile")}>Change my country or province</Btn>{!d.available ? <Note>The feed does not learn from anyone at the moment. The newest posts come first.</Note> : <>
        {d.personalise && <><H2>What the feed learned</H2>{d.learned.length ? <><View>{d.learned.map((x: Row) => <View key={x.tag} style={[s.item, { flexDirection: "row", alignItems: "center", gap: 12 }]}><View style={{ flex: 1 }}><P bold>{x.name[0].toUpperCase() + x.name.slice(1)}</P><P soft>{learnedText(x)}</P></View><Act small done="Forgotten." run={forget(`/feed/learned?tag=${encodeURIComponent(x.tag)}`)}>Forget</Act></View>)}</View><Act confirm={{ title: "Forget everything it learned?", text: "Your topics and industries stay. What it learned from your use is erased and does not come back.", yes: "Forget everything" }} done="Everything is forgotten." run={forget("/feed/learned")}>Forget everything</Act></> : <P soft>Nothing yet. Open, save or hide a few posts, and you see here what it makes of that.</P>}</>}
        <H2>{d.personalise ? "Personalising is on" : "Personalising is off"}</H2><P soft>{d.personalise ? "The posts that fit you best come first. Switch it off, and you see the newest first. We then erase what it learned." : "You see the newest posts first, and nothing is learned from what you do."}</P>
        <Act kind={d.personalise ? "line" : "main"} done={d.personalise ? "Switched off, and what it learned is erased." : "Switched on."} run={async () => { await api("/feed/settings", { method: "PUT", body: { personalise: !d.personalise } }); l.reload(); }}>{d.personalise ? "Switch it off" : "Switch it on"}</Act>
        <H2>What we promise</H2>{FEED_PROMISES.map((x) => <P key={x}>{x}</P>)}</>}</>}</>}</From>}</Screen>;
}
