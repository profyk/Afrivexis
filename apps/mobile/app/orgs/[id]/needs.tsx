import { router, useLocalSearchParams } from "expo-router";
import { View } from "react-native";
import { countryName, currencyOf, day, flagEmoji, GOAL, goalForm, HOW_FAR, needAmount, needForm, plural, SEEN_BY, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Act, Badge, Btn, FormBtn, From, H1, H2, P, Screen } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

const STATE: Record<string, string> = { open: "Open", met: "Found", closed: "Closed", ended: "Ended" };
/** What a business needs and wants to achieve. Written once, and we keep looking. */
export default function Needs() {
  const { id } = useLocalSearchParams<{ id: string }>(), { api, me, meta } = useApp(), { s } = useTheme(), o: Row | undefined = me?.organisations.find((x: Row) => x.id === id), at = `/organisations/${id}`, l = useLoad(o ? `${at}/needs` : null, true);
  if (!o) return <Screen title="What we need"><P>You do not have access to this organisation.</P></Screen>;
  const set = (n: string, state: string) => async () => { await api(`${at}/needs/${n}/state`, { method: "POST", body: { state } }); l.reload(); };
  return <Screen title="What we need" from={l}><H1>What we need</H1><P soft>Say what you are looking for. We look in Africa first and then, if you like, at checked sellers from abroad. We tell you who fits and why.</P><From from={l}>{(d) => <>
    {d.can_edit && <FormBtn kind="gold" label="Add a need" fields={needForm} start={{ kind: "product", how_often: "once", country_code: o.country_code, look: "abroad", visibility: "matches", currency: currencyOf(meta.countries, o.country_code) }} done="Saved. We are looking." send={async (v) => { await api(`${at}/needs`, { method: "POST", body: v }); l.reload(); }} />}
    {d.needs.length ? d.needs.map((n: Row) => <View key={n.id} style={[s.item, { gap: 6 }]}><View style={s.row}><P bold>{n.title}</P><Badge tone={n.state === "open" ? "good" : n.state === "ended" ? "warn" : "plain"}>{STATE[n.state]}</Badge>{n.visibility !== "matches" && <Badge>{SEEN_BY[n.visibility as keyof typeof SEEN_BY]}</Badge>}</View>
      <P soft>{[`${flagEmoji(n.country_code)}  ${countryName(n.country_code)}`, needAmount(n), n.needed_by && `by ${day(n.needed_by)}`, n.kind !== "transport" && n.look !== "abroad" && HOW_FAR[n.look as keyof typeof HOW_FAR]].filter(Boolean).join(" · ")}</P>{n.state === "open" && <P>{n.matches ? plural(n.matches, "business fits", "businesses fit") : `Nobody fits yet. We keep looking until ${day(n.expires_on)}.`}</P>}
      {d.can_edit && <View style={s.row}>{n.state === "open" ? <Act small run={set(n.id, "met")} done="Good. We stop looking.">We found it</Act> : <Act small run={set(n.id, "open")} done="We are looking again.">We still need it</Act>}<FormBtn small label="Edit" title={n.title} fields={needForm} start={{ ...n, amount: n.amount == null ? null : String(n.amount), budget: n.budget == null ? null : String(n.budget) }} done="Saved." send={async (v) => { await api(`${at}/needs/${n.id}`, { method: "PUT", body: v }); l.reload(); }} /></View>}</View>) : <P>Add the first thing you need. It takes about a minute.</P>}
    <Btn onPress={() => router.push(`/orgs/${id}/supply`)}>Plan a whole project</Btn>
    <Btn onPress={() => router.push(`/orgs/${id}/partners`)}>Businesses that fit</Btn>
    <H2>What you want to achieve</H2>{d.goals.length ? <View style={s.row}>{d.goals.map((g: Row) => <Badge key={g.goal} tone="info">{GOAL[g.goal as keyof typeof GOAL]}</Badge>)}</View> : <P soft>Nothing chosen yet.</P>}
    {d.can_edit_goals && <FormBtn label={d.goals.length ? "Change your goals" : "Choose goals"} fields={goalForm} start={{ goals: d.goals.map((g: Row) => g.goal), countries: [...new Set(d.goals.flatMap((g: Row) => g.countries))], note: d.goals[0]?.note }} done="Saved." send={async (v) => { await api(`${at}/goals`, { method: "PUT", body: { goals: (v.goals ?? []).map((goal: string) => ({ goal, countries: v.countries ?? [], note: v.note ?? "" })) } }); l.reload(); }} />}</>}</From></Screen>;
}
