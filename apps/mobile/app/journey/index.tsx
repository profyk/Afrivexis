import { router } from "expo-router";
import { View } from "react-native";
import type { Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Badge, From, H1, P, Screen, SignInFirst, Tap } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Journey() {
  const { s } = useTheme();
  const { signedIn } = useApp(), l = useLoad(signedIn ? "/impact/journey" : null, true);
  return <Screen title="Ten steps" from={signedIn ? l : undefined}><H1>From an idea to a business</H1><P>Work at your own speed. Your notes are private.</P>{signedIn === false ? <SignInFirst why="Join free to keep your plan and your progress." /> : <From from={l}>{(d) => <><P bold>{`${d.completed} of ${d.steps.length} finished`}</P><View>{d.steps.map((x: Row) => <Tap key={x.id} icon={x.completed_at ? "checkmark-circle-outline" : "footsteps-outline"} look={x.completed_at ? "green" : x.tasks_done.length ? "gold" : "navy"} onPress={() => router.push(`/journey/${x.position}`)}><P bold>{`${x.position}. ${x.title}`}</P><P soft lines={2}>{x.purpose}</P><View style={s.row}>{x.completed_at ? <Badge tone="good">Finished</Badge> : x.tasks_done.length ? <Badge tone="info">{`${x.tasks_done.length} of ${x.tasks.length} done`}</Badge> : null}</View></Tap>)}</View></>}</From>}</Screen>;
}
