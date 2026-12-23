import { router, useLocalSearchParams } from "expo-router";
import { View } from "react-native";
import { day, FACT, initials, sectorIcon, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Btn, Card, From, go, Grid, H1, H2, Note, open, OppRow, P, Screen, Tile, web } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Industry() {
  const { s } = useTheme(), { t } = useApp(), { code } = useLocalSearchParams<{ code: string }>(), l = useLoad(`/sectors/${code}`);
  const to = (list: Row[], title: string) => !!list.length && <View style={{ gap: 10 }}><H2>{title}</H2>{list.map((x) => <Card key={x.code} style={{ alignItems: "center" }} tile={<Tile icon={sectorIcon(x.code, x.parent)} />} onPress={() => router.push(`/industries/${x.code}`)}><P bold>{x.name}</P><P soft>{x.why}</P></Card>)}</View>;
  return <Screen wide title={t("nav.sectors")} from={l}><From from={l}>{(d) => <><View style={{ gap: 8 }}><H1>{d.name}</H1>{d.intro && <P>{d.intro}</P>}</View>
    {d.caution && <Note tone="warn" title="Before you buy">{d.caution}</Note>}
    {!!d.parts.length && <View style={s.row}>{d.parts.map((p: Row) => <Btn key={p.id} small onPress={() => router.push(`/industries/${p.code}`)}>{p.name}</Btn>)}</View>}
    {!!d.tools.length && <View style={s.row}>{d.tools.map((x: Row) => <Btn key={x.path} small onPress={() => go(x.path)}>{x.label}</Btn>)}</View>}
    <H2>Companies</H2>{d.companies.items.length ? <Grid tablet={2}>{d.companies.items.slice(0, 6).map((c: Row) => <Card key={c.id} style={{ flexGrow: 1 }} tile={<Tile text={initials(c.name)} look="gold" />} onPress={() => router.push(`/companies/${c.slug}`)}><P bold>{c.name}</P>{c.tagline && <P soft>{c.tagline}</P>}</Card>)}</Grid> : <P soft>No companies here yet.</P>}
    <H2>Open work</H2>{d.opportunities.items.length ? <Grid tablet={2}>{d.opportunities.items.map((o: Row) => <OppRow key={o.id} o={o} />)}</Grid> : <P soft>No open work in this industry today.</P>}
    {!!d.funding.items.length && <><H2>Money to grow</H2><Grid tablet={2}>{d.funding.items.map((o: Row) => <OppRow key={o.id} o={o} />)}</Grid></>}
    {to(d.needs, "What this industry needs")}{to(d.needed_by, "Who needs this industry")}
    {Object.entries(FACT).map(([k, v]) => { const list = d.facts.filter((f: Row) => f.kind === k); return !!list.length && <View key={k} style={{ gap: 4 }}><H2>{v}</H2>{list.map((f: Row) => <View key={f.id} style={s.item}><P bold>{f.country_code ? `${f.title} (${f.country_code})` : f.title}</P><P>{f.body}</P><P soft>{`Source: ${f.source_name}, read on ${day(f.checked_on)}`}</P><Btn small onPress={() => void open(f.source_url)}>Read the source</Btn></View>)}</View>; })}
    {!!d.facts.length && <Note title="Information, not advice">Rules change. The office named as the source has the last word, so ask it before you act.</Note>}
    <Btn onPress={() => void web(`/sectors/${d.code}`)}>See products and more on the website</Btn></>}</From></Screen>;
}
