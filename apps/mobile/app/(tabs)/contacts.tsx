import { useState } from "react";
import { View } from "react-native";
import type { Row } from "@afrivexis/shared";
import { Contact, NoPage, useInvestor } from "@/home/investor";
import { Need } from "@/home/need";
import { Soon } from "@/home/parts";
import { Chip, From, P, Screen } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

const over = (c: Row) => c.status === "declined" || (!!c.outcome && c.outcome !== "in_discussion");
const SHOW: [string, (c: Row) => boolean, string][] = [["To answer", (c) => c.status === "pending" && c.started_by === "business", "Nobody is waiting for your answer."], ["Talking", (c) => c.status === "accepted" && !over(c), "You are not talking to anyone now."], ["Sent", (c) => c.status === "pending" && c.started_by === "investor", "You have no message that waits for an answer."], ["Finished", over, "Nothing is finished yet."]];
function List({ org }: { org: Row }) {
  const { s } = useTheme(), v = useInvestor(org), [chosen, set] = useState<number | null>(null);
  return <Screen title="Contacts" from={v.contacts}><From from={v.pages} wait={<Soon />}>{() => !v.page ? <NoPage /> : <From from={v.contacts} wait={<Soon />}>{(all) => { const at = chosen ?? Math.max(0, SHOW.findIndex(([, f]) => all.some(f))), [, f, none] = SHOW[at], list = all.filter(f); return <>
    <View style={s.row}>{SHOW.map(([label, g], i) => <Chip key={label} on={i === at} onPress={() => set(i)}>{`${label}, ${all.filter(g).length}`}</Chip>)}</View>
    {list.length ? list.map((c) => <Contact key={c.id} c={c} reload={v.contacts.reload} />) : <P soft>{none}</P>}</>; }}</From>}</From></Screen>;
}
export default function Contacts() { return <Need kind="investor" title="Contacts" why="Sign in to answer businesses that wrote to you.">{(org) => <List key={org.id} org={org} />}</Need>; }
