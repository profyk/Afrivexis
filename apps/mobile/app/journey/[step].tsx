import { useLocalSearchParams } from "expo-router";
import { View } from "react-native";
import type { Row } from "@afrivexis/shared";
import { useAct, useApp, useLoad } from "@/lib/app";
import { Btn, Check, Form, From, go, H1, H2, P, Screen, SignInFirst } from "@/lib/ui";
export default function Step() {
  const { step } = useLocalSearchParams<{ step: string }>(), { api, signedIn } = useApp(), l = useLoad(signedIn ? "/impact/journey" : null, true), { act } = useAct();
  return <Screen title={`Step ${step}`}>{signedIn === false ? <SignInFirst why="Join free to keep your plan." /> : <From from={l}>{(d) => { const x: Row | undefined = d.steps.find((y: Row) => String(y.position) === step); if (!x) return <P>This step was not found.</P>; return <><H1>{x.title}</H1><P>{x.purpose}</P>{x.lesson_slug && <Btn onPress={() => go(`/learn/${x.lesson_slug}`)}>{`Read: ${x.lesson_title}`}</Btn>}<H2>What to do</H2><View>{x.tasks.map((task: string, i: number) => <Check key={task} on={x.tasks_done.includes(i)} onChange={(on) => void act(async () => { await api(`/impact/journey/${x.id}`, { method: "PUT", body: { notes: x.notes, tasks_done: on ? [...x.tasks_done, i] : x.tasks_done.filter((n: number) => n !== i) } }); l.reload(); })}>{task}</Check>)}</View>
    <H2>My notes</H2><Form key={x.id} fields={[{ name: "notes", label: "Only you can read these", kind: "long" }]} start={{ notes: x.notes }} done="Saved." send={async (v) => { await api(`/impact/journey/${x.id}`, { method: "PUT", body: { ...v, tasks_done: x.tasks_done } }); l.reload(); }} /></>; }}</From>}</Screen>;
}
