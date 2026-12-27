import { router, useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { View } from "react-native";
import { countryName, currencyOf, day, flagEmoji, MATCH_WHY, money, needAmount, needForm, plural, WHY_NOT, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Act, Badge, Btn, Chip, FormBtn, From, go, H1, Note, P, Pages, Screen } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

const SIGN: Record<string, [string, string]> = { yes: ["✓", "Fits"], partly: ["!", "Fits partly"], unknown: ["?", "To ask"] };
/** Businesses that fit, with the reasons, made for one hand. Nothing private is shared before both sides agree to talk. */
export default function Partners() {
  const { id } = useLocalSearchParams<{ id: string }>(), { me } = useApp(), { s } = useTheme(), o: Row | undefined = me?.organisations.find((x: Row) => x.id === id);
  const [chosen, setSide] = useState(""), first = useLoad(o ? `/organisations/${id}/matches?side=auto&size=1` : null), [view, setView] = useState("open"), [turn, setTurn] = useState(0), [abroad, setAbroad] = useState(false), side = chosen || first.data?.side;
  const near = useLoad(o && side === "buyer" && !abroad ? `/organisations/${id}/matches?side=buyer&view=${view}&size=1` : null);
  if (!o) return <Screen title="Businesses that fit"><P>You do not have access to this organisation.</P></Screen>;
  if (!side) return <Screen title="Businesses that fit"><From from={first}>{() => null}</From></Screen>;
  return <Pages key={`${side}${view}${turn}${abroad}`} path={`/organisations/${id}/matches?side=${side}&view=${view}${abroad ? "&abroad=true" : ""}`} empty={side === "buyer" ? "Nobody fits yet. Say what you need, and we keep looking." : "Nobody needs this yet. Show what you sell and the countries you deliver to."}
    row={(m) => <Match m={m} org={id} home={o.country_code} again={() => setTurn(turn + 1)} />} head={<><H1>Businesses that fit</H1><P soft>Found by our own rules, from what both sides wrote. Nobody can pay to be here.</P>
      <View style={s.row}><Chip on={side === "buyer"} onPress={() => setSide("buyer")}>They offer what we need</Chip><Chip on={side === "seller"} onPress={() => setSide("seller")}>They need what we offer</Chip></View>
      <View style={s.row}>{[["open", "All"], ["new", "New"], ["saved", "Saved"]].map(([k, label]) => <Chip key={k} on={view === k} onPress={() => setView(k)}>{label}</Chip>)}</View><Btn onPress={() => router.push(`/orgs/${id}/needs`)}>What we need</Btn>
      {side === "buyer" && !abroad && near.data?.more_abroad > 0 && <Note title="Sellers outside Africa"><P>{`${plural(near.data!.more_abroad, "checked seller", "checked sellers")} outside Africa also ${near.data!.more_abroad === 1 ? "fits" : "fit"}. The African businesses below are closer.`}</P><Btn small onPress={() => setAbroad(true)}>Look abroad too</Btn></Note>}</>} />;
}

function Match({ m, org, home, again }: { m: Row; org: string; home: string; again: () => void }) {
  const { api, meta } = useApp(), { C, s } = useTheme(), buyer = m.side === "buyer", far = buyer && m.near === "abroad", c = m.connection, state = (x: string) => api(`/matches/${m.id}/state`, { method: "POST", body: { organisation_id: org, state: x } });
  const answer = (a: string) => async () => { const r = await api(`/connections/${c.id}/answer`, { method: "POST", body: { answer: a } }); if (r.conversation_id) router.push(`/messages/${r.conversation_id}`); else again(); };
  return <View style={{ marginTop: 14, padding: 16, gap: 10, borderWidth: 1, borderColor: C.edge, borderRadius: 12, backgroundColor: C.surface }}>
    <View style={s.row}><Badge tone={m.closeness === "close" ? "good" : "info"}>{m.closeness === "close" ? "Fits well" : "Worth a look"}</Badge>{m.state === "new" && <Badge tone="gold">New</Badge>}<Badge>{m.other.verification_level ? `Verified, level ${m.other.verification_level}` : "Not verified"}</Badge>{far && <Badge tone="info">Outside Africa</Badge>}{buyer && m.near === "country" && <Badge tone="good">{m.same_town ? "In your town" : "In the country where you need it"}</Badge>}</View>
    <View><P bold>{m.other.name}</P><P soft>{`${flagEmoji(m.other.country_code)}  ${countryName(m.other.country_code)}`}</P></View>
    {m.other.caution && <Note tone="bad" title="Be careful with this business">{m.other.caution}</Note>}
    <View><P soft>{buyer ? "You need" : "They need"}</P><P bold>{m.need.title}</P><P soft>{[needAmount(m.need), `in ${countryName(m.need.country_code)}`, m.need.needed_by && `by ${day(m.need.needed_by)}`].filter(Boolean).join(" · ")}</P></View>
    <View><P soft>{buyer ? "They offer" : "You offer"}</P><P bold>{m.offer.name}</P>{m.offer.price_from && <P soft>{`From ${money(m.offer.price_from, m.offer.currency)}`}</P>}</View>
    {far && <><P soft>We checked the company, not the goods. Shipping, customs duty and VAT come on top of the price.</P><Btn small onPress={() => go(`/products/${m.offer.id}`)}>What to check before you import</Btn></>}
    <View style={{ gap: 6 }}>{m.reasons.map((r: Row) => <View key={r.what} style={{ flexDirection: "row", gap: 10 }} accessible accessibilityLabel={`${SIGN[r.fits][1]}: ${r.text}`}><P bold style={{ width: 16 }}>{SIGN[r.fits][0]}</P><View style={{ flex: 1 }}><P>{r.text}</P><P soft>{MATCH_WHY[r.label as keyof typeof MATCH_WHY]}</P></View></View>)}</View>
    {c?.status === "accepted" ? <Btn kind="main" onPress={() => router.push("/messages")}>Messages</Btn> : c?.incoming ? <><Note title="They wrote to you">{c.purpose}</Note><Act kind="main" run={answer("accepted")}>Accept and talk</Act><Act run={answer("declined")}>Decline</Act></> : c ? <Badge tone="info">Asked. Waiting for their answer</Badge>
      : <FormBtn kind="main" label="Ask to talk" title={`Write to ${m.other.name}`} submit="Send" done="Sent. We tell you when they answer." start={{ message: buyer ? `We need ${m.need.title}${needAmount(m.need) ? `, ${needAmount(m.need)}` : ""}, in ${countryName(m.need.country_code)}. Can you supply it?` : `You are looking for ${m.need.title}. We offer ${m.offer.name}. Shall we talk?` }} fields={[{ name: "message", label: "Your message", kind: "long", required: true, max: 2000, help: "They see your business name and this message. Never pay a stranger before you have checked them." }]} send={async (v) => { await api(`/matches/${m.id}/connect`, { method: "POST", body: { ...v, organisation_id: org } }); again(); }} />}
    <View style={s.row}>{m.state !== "saved" && <Act small run={async () => { await state("saved"); again(); }} done="Saved.">Save</Act>}
      <FormBtn small label="Not for us" title="Why does it not fit?" submit="Remove it" done="Removed. Thank you, this helps us to do better." fields={[{ name: "reason", label: "Reason", kind: "select", required: true, options: Object.entries(WHY_NOT).map(([value, label]) => ({ value, label })) }]} send={async (v) => { await api(`/matches/${m.id}/feedback`, { method: "PUT", body: { ...v, organisation_id: org, helpful: false } }); await state("dismissed"); again(); }} />
      {m.need.kind === "product" && m.other.country_code !== home && <FormBtn small label="Find transport" title="Who can carry it?" submit="Look for them" done="Saved. We are looking." fields={needForm} start={{ kind: "transport", how_often: "once", look: "abroad", visibility: "matches", currency: currencyOf(meta.countries, home), title: `Transport for ${m.offer.name}`.slice(0, 200), from_country: buyer ? m.other.country_code : home, country_code: m.need.country_code, amount: m.need.amount == null ? null : String(m.need.amount), unit: m.need.unit, needed_by: m.need.needed_by }} send={async (v) => { await api(`/organisations/${org}/needs`, { method: "POST", body: v }); router.push(`/orgs/${org}/needs`); }} />}
      {m.other.slug && <Btn small onPress={() => go(`/companies/${m.other.slug}`)}>See their page</Btn>}</View></View>;
}
