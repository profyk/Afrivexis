import { useLocalSearchParams } from "expo-router";
import { View } from "react-native";
import { BUSINESS_STAGE, countryName, day, INSTRUMENT, money, words, type Row } from "@afrivexis/shared";
import { amount, useInvestor } from "@/home/investor";
import { Need } from "@/home/need";
import { Fit, Soon } from "@/home/parts";
import { useApp, useLoad } from "@/lib/app";
import { Badge, Btn, Facts, FormBtn, From, go, H1, H2, Note, P, Screen, Status } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

/** One business that looks for investment: what fits, what our team confirmed, and what the owners say themselves. */
function Case({ org, id }: { org: Row; id: string }) {
  const { s, C } = useTheme(), { api } = useApp(), v = useInvestor(org), l = useLoad(v.page && v.checked && v.open ? `/investment/cases?page_id=${v.page.id}&my_criteria=false` : null, true);
  const part = (h: string, x?: string | null) => !!x && <View style={{ gap: 4 }}><H2>{h}</H2><P>{x}</P></View>;
  return <Screen title="Business case" from={l}><From from={l} wait={<Soon />}>{(d) => { const c = d.items.find((x: Row) => x.id === id) as Row | undefined; if (!c) return <P>This business is not looking for investment now.</P>; return <>
    <View style={{ gap: 6 }}><H1>{c.title}</H1><P soft>{[c.company, countryName(c.country_code), BUSINESS_STAGE[c.stage as keyof typeof BUSINESS_STAGE]].filter(Boolean).join(", ")}</P></View>
    <View style={[s.card, { flexDirection: "column", backgroundColor: C.mist }]}><P soft>Looking for</P><P bold style={{ fontSize: 20, lineHeight: 28 }}>{amount(c)}</P><P>{c.instruments?.map((x: string) => (INSTRUMENT as Record<string, string>)[x] ?? words(x)).join(", ")}</P><Fit fit={c.fit} /></View>
    <P>{c.summary}</P>
    <View style={{ gap: 4 }}><H2>What we checked</H2>{c.checks?.confirmed.map((x: string) => <View key={x} style={[s.item, { flexDirection: "row", alignItems: "center", gap: 12 }]}><P style={{ flex: 1 }}>{x}</P><Badge tone="good">Confirmed</Badge></View>)}<P soft>{`Checked on ${day(c.checks?.checked_on ?? c.checked_on)}. Everything else is what the owners say themselves. This is not a recommendation to invest, borrow or join.`}</P></View>
    {part("What the money pays for", c.use_of_funds)}{part("Progress", c.progress)}{part("Team", c.team)}{!!c.figures && Object.values(c.figures).some(Boolean) && <View><H2>Figures from the owners</H2><Facts items={Object.entries(c.figures as Row).map(([k, x]) => [words(k), typeof x === "number" ? money(x, c.currency) : String(x ?? "")])} /></View>}
    {c.risks && <Note tone="warn" title="Risks the owners name">{c.risks}</Note>}
    {c.contact ? <View style={{ gap: 10 }}><Status value={c.contact.status} />{c.contact.conversation_id && <Btn kind="gold" onPress={() => go(`/messages/${c.contact.conversation_id}`)}>Open our messages</Btn>}</View> : <FormBtn kind="gold" label="Write to the owners" fields={[{ name: "message", label: "Your message", kind: "long", required: true, help: "They decide whether to answer. Never pay a fee to make or receive an investment." }]} submit="Send" done="Sent. We tell you when they answer." send={async (x) => { await api("/investment/contacts", { method: "POST", body: { ...x, investor_id: v.page!.id, case_id: c.id } }); l.reload(); }} />}
    {c.page_published && <Btn onPress={() => go(`/companies/${c.slug}`)}>See their company page</Btn>}<Note tone="warn" title="Know the risks">{d.risks}</Note></>; }}</From></Screen>;
}
export default function BusinessCase() { const { id } = useLocalSearchParams<{ id: string }>(); return <Need kind="investor" title="Business case" why="Sign in to read this business case.">{(org) => <Case key={org.id} org={org} id={id} />}</Need>; }
