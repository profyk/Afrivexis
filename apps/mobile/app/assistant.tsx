import { useState } from "react";
import { View } from "react-native";
import type { Row } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { Act, Form, go, H2, Note, P, Screen, SignInFirst, Tap } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Assistant() {
  const { s } = useTheme();
  const { api, signedIn, meta } = useApp(), [r, setR] = useState<Row | null>(null);
  if (signedIn === false) return <Screen title="Research assistant"><SignInFirst why="Sign in to ask a question." /></Screen>;
  return <Screen title="Research assistant"><P>Answers come only from what Afrivexis has published, with the sources shown.</P><Form fields={[{ name: "question", label: "Your question", kind: "long", required: true, max: 1000, help: "Do not type passwords, ID numbers or bank details." }]} submit="Ask" send={async (v) => setR(await api("/assistant/ask", { method: "POST", body: v }))} />{!meta.assistant_writes_answers && <Note>The assistant currently lists matching sources. It does not write answers yet.</Note>}
    {r && <><H2>Answer</H2>{r.message && <Note>{r.message}</Note>}{!!r.parts?.length && <P>{r.parts.map((p: Row) => p.text + [...new Set(p.citations.map((c: Row) => ` [${c.index + 1}]`))].join("")).join("")}</P>}{!!r.sources?.length && <View>{r.sources.map((x: Row, i: number) => <Tap key={i} onPress={() => go(x.path)}><P>{`${i + 1}. ${x.title}`}</P></Tap>)}</View>}<View style={s.row}>{[["helpful", "It helped"], ["wrong", "It is wrong"], ["outdated", "It is out of date"]].map(([k, l]) => <Act key={k} small done="Thank you." run={() => api(`/assistant/${r.id}/feedback`, { method: "POST", body: { feedback: k } })}>{l}</Act>)}</View></>}</Screen>;
}
