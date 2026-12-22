import { router } from "expo-router";
import { useState } from "react";
import { Image, TextInput, View } from "react-native";
import { CATEGORY, type PageOf, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Btn, C, From, H1, H2, Note, OppRow, P, s, Screen, Tap } from "@/lib/ui";
import { InviteBar } from "@/lib/invites";
export default function Home() {
  const { t, me, meta } = useApp(), [q, setQ] = useState(""), site = useLoad("/site"), fits = useLoad<Row[]>(me ? "/opportunities/recommended" : null, true), latest = useLoad<PageOf>("/opportunities?size=6&sort=closing", true);
  const find = () => router.push({ pathname: "/opportunities", params: q ? { q } : {} });
  return <Screen title={t("nav.home")} from={latest}>
    <View style={{ gap: 6 }}><View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}><Image source={require("../../assets/icon.png")} style={{ width: 52, height: 52, borderRadius: 11 }} accessibilityIgnoresInvertColors alt="" /><View style={{ flex: 1 }}><H1>{me ? `Hello, ${me.display_name.split(" ")[0]}` : "Afrivexis"}</H1></View></View><P soft>{site.data?.fields["home.title"] ?? "Connecting Africa to Opportunity"}</P></View>
    {site.data?.notices.map((n: Row) => <Note key={n.id} tone={n.level === "info" ? "info" : "warn"} title={n.title}>{n.body}</Note>)}<InviteBar />
    <View style={{ flexDirection: "row", gap: 8 }}><TextInput accessibilityLabel={t("home.search")} placeholder={t("home.search")} placeholderTextColor="#6b7896" style={[s.input, { flex: 1, minWidth: 0 }]} value={q} onChangeText={setQ} returnKeyType="search" onSubmitEditing={find} /><Btn kind="gold" onPress={find}>{t("act.search")}</Btn></View>
    <View>{Object.entries(CATEGORY).map(([k, l]) => <Tap key={k} onPress={() => router.push({ pathname: "/opportunities", params: { category: k } })}><P bold>{l}</P></Tap>)}</View>
    {!me && <View style={{ backgroundColor: C.sky, borderRadius: 10, padding: 16, gap: 10 }}><P bold>{t("home.new")}</P><Btn kind="main" onPress={() => router.push("/learn")}>{t("nav.start")}</Btn></View>}
    {!!fits.data?.length && <View><H2>For you</H2>{fits.data.slice(0, 5).map((o) => <OppRow key={o.id} o={o} why={o.why?.join(". ")} />)}</View>}
    <View><H2>Closing soon</H2><From from={latest}>{(d) => d.items.length ? <>{d.items.map((o) => <OppRow key={o.id} o={o} />)}</> : <P soft>Nothing is open right now.</P>}</From></View>
    <Btn onPress={() => router.push("/opportunities")}>See all opportunities</Btn>{meta.features.companies && <Btn onPress={() => router.push("/companies")}>Find a company</Btn>}</Screen>;
}
