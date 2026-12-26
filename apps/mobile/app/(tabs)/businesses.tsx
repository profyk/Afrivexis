import { useState } from "react";
import { View } from "react-native";
import type { Row } from "@afrivexis/shared";
import { CaseCard, Closed, NoPage, useInvestor } from "@/home/investor";
import { Need } from "@/home/need";
import { Soon } from "@/home/parts";
import { useLoad } from "@/lib/app";
import { Chip, From, Note, P, Screen } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

function List({ org }: { org: Row }) {
  const { s } = useTheme(), v = useInvestor(org), [mine, setMine] = useState(true), l = useLoad(v.page && v.checked && v.open ? `/investment/cases?page_id=${v.page.id}&my_criteria=${mine}` : null, true);
  return <Screen title="Businesses" from={l}><From from={v.pages} wait={<Soon />}>{() => !v.page ? <NoPage /> : !v.open ? <Closed /> : !v.checked ? <Note tone="warn" title="Your page needs a check first">You can see businesses once your own page has passed its check.</Note> : <>
    <View style={s.row}><Chip on={mine} onPress={() => setMine(true)}>Fits my page</Chip><Chip on={!mine} onPress={() => setMine(false)}>All businesses</Chip></View>
    <From from={l} wait={<Soon />}>{(d) => d.items.length ? <>{d.items.map((c: Row) => <CaseCard key={c.id} c={c} />)}<Note tone="warn" title="Know the risks">{d.risks}</Note></> : <P soft>{mine ? "None fit your page now. Look at all businesses, or make your page wider." : "No business is looking for investment now."}</P>}</From></>}</From></Screen>;
}
export default function Businesses() { return <Need kind="investor" title="Businesses" why="Sign in to see businesses that look for investment.">{(org) => <List key={org.id} org={org} />}</Need>; }
