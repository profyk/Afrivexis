import { router } from "expo-router";
import { useState } from "react";
import { Image, Text, TextInput, useWindowDimensions, View } from "react-native";
import { CATEGORY, categoryLook, matchOrg, nextSteps, type PageOf, type Row, type Step } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Btn, Card, From, go, Grid, H2, Note, OppRow, P, Screen, Tile, Weave, WIDE } from "@/lib/ui";
import { FeedCard } from "@/lib/feed";
import { useTheme } from "@/lib/theme";
import { InviteBar } from "@/lib/invites";
import { PushBar } from "@/lib/push-ui";
import { Go, OnNavy, Soon } from "./parts";

export function PersonalHome() {
  const { C, s, dark } = useTheme(), { fontScale } = useWindowDimensions();
  const { t, me, meta, signedIn } = useApp(), [q, setQ] = useState(""), site = useLoad("/site"), fits = useLoad<Row[]>(me ? "/opportunities/recommended" : null, true), latest = useLoad<PageOf>("/opportunities?size=6&sort=closing", true), news = useLoad<Row>(meta.features.feed ? `/feed?size=4${me ? "&view=for_you" : ""}` : null, true);
  const org = matchOrg(me), match = useLoad<PageOf>(org ? `/opportunities/matches?org=${org.id}` : null, true), saved = useLoad<Row[]>(me ? "/opportunities/saved" : null, true), plan = useLoad(me && meta.features.impact ? "/impact/journey" : null, true);
  // Wait for every answer, so the cards don't change places while someone reaches for one.
  const wait = signedIn !== false && (!me || [...(org ? [match] : []), saved, ...(meta.features.impact ? [plan] : [])].some((x) => !x.data && !x.error));
  const steps: Step[] = me ? nextSteps({ me, org, matches: match.data?.items, saved: saved.data, journey: plan.data }) : [], [first, ...rest] = steps;
  const find = () => router.push({ pathname: "/opportunities", params: q ? { q } : {} }), motto = site.data?.fields["home.title"] ?? "Connecting Africa to Opportunity";
  const top = <View><View style={{ backgroundColor: C.navy }}><View style={{ padding: 16, paddingTop: 4, gap: 14, width: "100%", maxWidth: WIDE, alignSelf: "center" }}>
    <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}><View style={{ flex: 1, gap: 6 }}><Text accessibilityRole="header" style={[s.h1, { color: C.white, fontSize: 28, lineHeight: 34 }]}>{me ? `Hello, ${me.display_name.split(" ")[0]}` : motto}</Text>{me && <P style={{ color: "#dbe4f5" }}>{motto}</P>}</View><Image source={require("../assets/africa.png")} style={{ width: 96, height: 100 }} accessibilityIgnoresInvertColors accessibilityElementsHidden importantForAccessibility="no" alt="" /></View>
    <View style={{ flexDirection: "row", gap: 8, maxWidth: 620 }}><TextInput accessibilityLabel={t("home.search")} placeholder={t("home.search")} placeholderTextColor={C.hint} style={[s.input, { flex: 1, minWidth: 0, borderColor: dark ? C.edge : C.white }]} value={q} onChangeText={setQ} returnKeyType="search" onSubmitEditing={find} /><Btn kind="gold" onPress={find}>{t("act.search")}</Btn></View></View></View><Weave /></View>;
  return <Screen wide top={top} title={t("nav.home")} from={latest}><OnNavy />
    {site.data?.notices.map((n: Row) => <Note key={n.id} tone={n.level === "info" ? "info" : "warn"} title={n.title}>{n.body}</Note>)}<InviteBar />
    {signedIn !== false && <View style={{ gap: 10 }}><H2>Your next steps</H2>{wait ? <Soon /> : <View>{first && <Card style={{ alignItems: "center", borderColor: C.edge }} tile={<Tile icon={first.icon} look={first.look} size={52} />} onPress={() => go(first.to)}><P bold>{first.title}</P><P soft>{first.text}</P></Card>}{rest.map((x) => <Go key={x.key} icon={x.icon} look={x.look} title={x.title} line={x.text} onPress={() => go(x.to)} />)}</View>}</View>}<PushBar />
    {signedIn === false && <Card tile={<Tile icon="bulb-outline" look="gold" />} style={{ alignItems: "center" }} onPress={() => router.push("/learn")}><P bold>{t("home.new")}</P><P soft>Short lessons in plain words.</P></Card>}
    <View style={{ gap: 10 }}><H2>Find</H2><Grid tablet={6} phone={fontScale > 1.25 ? 2 : 3}>{Object.entries(CATEGORY).map(([k, l]) => <Card key={k} column style={{ flexGrow: 1, paddingHorizontal: 6, alignItems: "center", gap: 8 }} tile={<Tile {...categoryLook(k)} />} onPress={() => router.push({ pathname: "/opportunities", params: { category: k } })}><Text style={{ fontSize: 14, lineHeight: 19, fontWeight: "600", textAlign: "center", color: C.ink }}>{l}</Text></Card>)}</Grid></View>
    {!!fits.data?.length && <View style={{ gap: 10 }}><H2>For you</H2><Grid tablet={2}>{fits.data.slice(0, 6).map((o) => <OppRow key={o.id} o={o} why={o.why?.join(". ")} />)}</Grid></View>}
    {!!news.data?.items.length && <View style={{ gap: 10 }}><H2>What is new</H2><Grid tablet={2}>{news.data.items.map((c: Row) => <FeedCard key={c.key} c={c} />)}</Grid><Btn onPress={() => router.push("/feed")}>Open the news feed</Btn></View>}
    <View style={{ gap: 10 }}><H2>Closing soon</H2><From from={latest}>{(d) => d.items.length ? <Grid tablet={2}>{d.items.map((o) => <OppRow key={o.id} o={o} />)}</Grid> : <P soft>Nothing is open right now.</P>}</From></View>
    <Btn onPress={() => router.push("/opportunities")}>See all opportunities</Btn>{meta.features.sector_pages && <Btn onPress={() => router.push("/industries")}>See every industry</Btn>}{meta.features.companies && <Btn onPress={() => router.push("/companies")}>Find a company</Btn>}</Screen>;
}
