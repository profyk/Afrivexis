import { useLocalSearchParams } from "expo-router";
import { View } from "react-native";
import { type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Act, Btn, From, H1, H2, open, P, Prose, Report, Screen, share } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Lesson() {
  const { s } = useTheme();
  const { slug } = useLocalSearchParams<{ slug: string }>(), { api, me, t } = useApp(), l = useLoad(`/content/lesson/${slug}`, true);
  return <Screen title={t("nav.learn")} from={l}><From from={l}>{(a) => <><H1>{a.title}</H1><P soft>{a.summary}</P><Prose>{a.body}</Prose>{me && <Act kind="main" done="Well done. Your progress is saved." run={async () => { await api(`/content/lessons/${a.id}/done`, { method: "PUT" }); l.reload(); }}>{a.completed ? "Mark as finished again" : "I finished this lesson"}</Act>}
    {!!a.sources.length && <><H2>Sources</H2>{a.sources.map((x: Row) => <Btn key={x.url} onPress={() => void open(x.url)}>{x.title}</Btn>)}</>}<View style={s.row}><Btn small onPress={() => void share(a.title, `/learn/${a.slug}`)}>{t("act.share")}</Btn><Report type="article" id={a.id} /></View></>}</From></Screen>;
}
