import { useLocalSearchParams } from "expo-router";
import { router } from "expo-router";
import { useState } from "react";
import { TextInput, View } from "react-native";
import { ApiError, countryName, FIRST_JOB, flagEmoji, NEED_UNIT, planBody, planCompanies, planItems, planMessage, plural, projectForm, type PlanItem, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Act, Badge, Btn, Check, Chip, Form, FormBtn, From, H1, H2, Note, P, Screen } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

/** From one sentence to everything a job needs, and to the companies that have it. The job can be won here or anywhere else. */
export default function Supply() {
  const { id } = useLocalSearchParams<{ id: string }>(), { me } = useApp(), o: Row | undefined = me?.organisations.find((x: Row) => x.id === id), [name, setName] = useState<string | null>(null);
  if (!o) return <Screen title="Plan a project"><P>You do not have access to this organisation.</P></Screen>;
  return name ? <Project org={id} name={name} back={() => setName(null)} /> : <Start org={id} o={o} open={setName} />;
}

function FirstJob() {
  const { s } = useTheme(), [on, set] = useState(false);
  return <View style={{ gap: 8, marginTop: 16 }}><Btn onPress={() => set(!on)}>{on ? "Close the advice" : "Is this your first big job?"}</Btn>{on && <>{FIRST_JOB.map((x) => <View key={x.title} style={s.item}><P bold>{x.title}</P><P>{x.text}</P></View>)}<P soft>This is general advice. Your contract and the law of the country decide.</P></>}</View>;
}

function Start({ org, o, open }: { org: string; o: Row; open: (x: string) => void }) {
  const { api } = useApp(), { s } = useTheme(), old = useLoad<Row[]>(`/organisations/${org}/supply`, true);
  const [text, setText] = useState(""), [lists, setLists] = useState<Row[] | null>(null), [code, setCode] = useState<string | null>(null), [items, setItems] = useState<PlanItem[]>([]), [own, setOwn] = useState("");
  const pick = (c: string | null, all = lists) => { setCode(c); setItems(planItems(all?.find((x) => x.code === c))); };
  const change = (key: string, v: Partial<PlanItem>) => setItems((x) => x.map((i) => i.key === key ? { ...i, ...v } : i));
  const add = () => { const title = own.trim(); if (title.length < 3 || items.some((i) => i.title.toLowerCase() === title.toLowerCase())) return; setItems((x) => [...x, { key: `own${title}`, group: "Added by you", title, kind: "product", unit: "each", on: true, amount: "" }]); setOwn(""); };
  const chosen = planBody(items).length;
  return <Screen title="Plan a project" from={old}><H1>Plan a project</H1><P soft>Did you win a job, here or anywhere else? Tell us what you will do. We list what it usually needs, and show you companies that can supply it.</P>
    <P bold>What will you do?</P><TextInput accessibilityLabel="What will you do?" multiline maxLength={500} style={[s.input, { minHeight: 90, textAlignVertical: "top" }]} value={text} onChangeText={setText} placeholder="I won a tender to build a new road" />
    <Act kind={lists ? "line" : "main"} run={async () => { if (text.trim().length < 3) throw new ApiError(422, "invalid", "Write what you will do first.", {}); const d = await api(`/supply-lists?q=${encodeURIComponent(text.slice(0, 500))}`); setLists(d.lists); pick(d.best, d.lists); }}>Show what I need</Act>
    {lists && <><H2>What you need</H2>{!code && <Note title="Choose the kind of project">We could not tell from your words. You can also add your own things below.</Note>}
      <View style={s.row}>{lists.map((x) => <Chip key={x.code} on={x.code === code} onPress={() => pick(x.code)}>{x.title}</Chip>)}</View><P soft>A starting list. Untick what you don’t need. Take the amounts from your plans or your engineer, or leave them open.</P>
      {[...new Set(items.map((i) => i.group))].map((g) => <View key={g}><P bold style={{ marginTop: 12 }}>{g}</P>{items.filter((i) => i.group === g).map((i) => <View key={i.key} style={s.item}><Check on={i.on} onChange={(on) => change(i.key, { on })}>{i.title}</Check>
        {i.on && <View style={s.row}>{i.can_hire && <><Chip on={!i.hire} onPress={() => change(i.key, { hire: false })}>Buy</Chip><Chip on={!!i.hire} onPress={() => change(i.key, { hire: true })}>Hire</Chip></>}{i.unit && <><TextInput accessibilityLabel={`Amount: ${i.title}`} keyboardType="decimal-pad" placeholder="Amount" style={[s.input, { width: 110 }]} value={i.amount} onChangeText={(x) => change(i.key, { amount: x.replace(/[^\d.,]/g, "") })} /><P soft>{NEED_UNIT[i.unit][1]}</P></>}</View>}</View>)}</View>)}
      <P bold>Something else</P><TextInput accessibilityLabel="Something else" maxLength={200} style={s.input} value={own} onChangeText={setOwn} onSubmitEditing={add} /><Btn small onPress={add}>Add</Btn>
      <H2>Where and when</H2><Form fields={projectForm} start={{ country_code: o.country_code, look: "abroad" }} submit={chosen ? `Find companies for ${plural(chosen, "thing")}` : "Choose at least one thing"} done="Saved. We are looking." send={async (v) => { if (!chosen) throw new ApiError(422, "invalid", "Choose at least one thing.", {}); const d = await api(`/organisations/${org}/supply`, { method: "POST", body: { ...v, items: planBody(items) } }); open(d.project); }} /></>}
    <FirstJob /><From from={old}>{(d) => d.length ? <><H2>Your projects</H2>{d.map((p) => <View key={p.project} style={[s.item, { gap: 6 }]}><P bold>{p.project}</P><P soft>{`${flagEmoji(p.country_code)}  ${countryName(p.country_code)} · ${p.met} of ${plural(p.items, "thing")} found`}</P><Btn small onPress={() => open(p.project)}>Open</Btn></View>)}</> : null}</From></Screen>;
}

const AT_ONCE = 10;
function Project({ org, name, back }: { org: string; name: string; back: () => void }) {
  const { api } = useApp(), { s } = useTheme(), [abroad, setAbroad] = useState(false), l = useLoad(`/organisations/${org}/supply/project?name=${encodeURIComponent(name)}${abroad ? "&abroad=true" : ""}`, true), [picked, setPicked] = useState<Record<string, boolean>>({}), [failed, setFailed] = useState<string[]>([]);
  return <Screen title={name} from={l}><H1>{name}</H1><P soft>Companies that can supply what this project needs. They hear from you only when you ask.</P><Btn small onPress={back}>All projects</Btn><From from={l}>{(d) => {
    const companies = planCompanies(d.items), free = companies.filter((c) => !c.connection), on = (c: typeof companies[number]) => picked[c.other.id] ?? (c.best && free.indexOf(c) < AT_ONCE), chosen = free.filter(on), none = d.items.filter((n: Row) => n.state === "open" && !n.matches.length), place = d.items[0].place;
    return <>{!!failed.length && <Note tone="warn" title="Some were not asked">{failed.join("\n")}</Note>}<H2>Who can supply it</H2>
      {companies.length ? companies.map((c) => <View key={c.other.id} style={[s.item, { gap: 6 }]}>{c.connection ? <P bold>{c.other.name}</P> : <Check on={on(c)} onChange={(x) => setPicked((y) => ({ ...y, [c.other.id]: x }))}>{c.other.name}</Check>}
        <P soft>{`${flagEmoji(c.other.country_code)}  ${countryName(c.other.country_code)}`}</P><View style={s.row}>{c.near === "abroad" && <Badge tone="info">Outside Africa</Badge>}{c.same_town && <Badge tone="good">In your town</Badge>}<Badge>{c.other.verification_level ? `Verified, level ${c.other.verification_level}` : "Not verified"}</Badge></View>
        {c.other.caution && <Note tone="bad" title="Be careful with this business">{c.other.caution}</Note>}{c.matches.map((m) => <P key={m.id}>{`${m.need.title}: ${m.offer.name}. ${m.closeness === "close" ? "Fits well" : "Worth a look"}`}</P>)}
        {c.near === "abroad" && <P soft>We checked the company, not the goods. Shipping, customs duty and VAT come on top.</P>}
        {c.connection && (c.connection.status === "accepted" ? <Btn small kind="main" onPress={() => router.push("/messages")}>Messages</Btn> : c.connection.incoming ? <Btn small kind="main" onPress={() => router.push(`/orgs/${org}/partners`)}>They wrote to you. Answer</Btn> : <Badge tone="info">Asked. Waiting for their answer</Badge>)}</View>) : <P>We are looking. New companies can take a minute to appear. When somebody joins later who fits, we tell you.</P>}
      {chosen.length > AT_ONCE ? <P>{`Ask at most ${AT_ONCE} companies at once.`}</P> : !!chosen.length && <FormBtn kind="main" label={`Introduce us to ${plural(chosen.length, "company", "companies")}`} title="Ask to talk" submit="Send" fields={[{ name: "note", label: "Your note", kind: "long", max: 500, help: "Each company sees your business name, what you need from it and this note. Messages open when it accepts." }]} send={async (v) => {
        const bad: string[] = [];
        for (const c of chosen) try { await api(`/matches/${c.matches[0].id}/connect`, { method: "POST", body: { organisation_id: org, message: [planMessage(c.matches, place), v.note].filter(Boolean).join("\n\n") } }); } catch (e) { bad.push(`${c.other.name}: ${e instanceof Error ? e.message : "Something went wrong."}`); }
        setFailed(bad); setPicked({}); l.reload(); }} />}
      {!abroad && <Btn small onPress={() => setAbroad(true)}>Look abroad too</Btn>}
      {!!none.length && !!companies.length && <><H2>Nobody fits yet</H2><P>{none.map((n: Row) => n.title).join(", ")}</P><P soft>We keep looking and tell you.</P></>}</>; }}</From><FirstJob /></Screen>;
}
