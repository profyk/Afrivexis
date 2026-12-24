import { router } from "expo-router";
import { LESSON_TOPIC, words, type PageOf } from "@afrivexis/shared";
import { View } from "react-native";
import { useApp, useLoad } from "@/lib/app";
import { Badge, Btn, From, H2, P, Screen, Tap, web } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Learn() {
  const { s } = useTheme();
  const { me, meta } = useApp(), l = useLoad<PageOf>("/content?kind=lesson", true);
  return <Screen title="Learn" from={l}><P>Short lessons in plain words. They stay on your phone, so you can read them again without data.</P>{meta.features.impact && <Btn kind="main" onPress={() => router.push("/journey")}>{me ? "My business plan in ten steps" : "Start a business in ten steps"}</Btn>}
    <From from={l}>{(d) => <>{[...new Set(d.items.map((x) => x.topic))].map((topic) => <View key={String(topic)}><H2>{LESSON_TOPIC[topic] ?? words(topic ?? "Lessons")}</H2>{d.items.filter((x) => x.topic === topic).map((x) => <Tap key={x.id} icon={x.completed ? "checkmark-circle-outline" : "book-outline"} look={x.completed ? "green" : "navy"} onPress={() => router.push(`/learn/${x.slug}`)}><P bold>{x.title}</P><P soft lines={2}>{x.summary}</P><View style={s.row}>{x.minutes && <Badge>{`${x.minutes} minutes`}</Badge>}{x.completed && <Badge tone="good">Done</Badge>}</View></Tap>)}</View>)}</>}</From><Btn onPress={() => void web("/future")}>Build your wall, one brick a day</Btn>{meta.features.gaps && <Btn onPress={() => void web("/gaps")}>Gaps to fill: if you consume it, produce it</Btn>}{meta.features.stories && <Btn onPress={() => void web("/news")}>Tutorials and news from merchants</Btn>}<Btn onPress={() => void web("/guides")}>Country guides on the website</Btn></Screen>;
}
