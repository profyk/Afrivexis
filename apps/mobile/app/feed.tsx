import { router, Stack, useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { FlatList, RefreshControl, ScrollView, View } from "react-native";
import { AFRICAN_COUNTRIES, FEED_SHOW, FEED_VIEW, feedQuery, feedShows, flagEmoji, query, type FeedView, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Post } from "@/lib/feed";
import { Btn, Choose, From, go, NARROW, Note, P, SignInFirst } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

export default function Feed() {
  const { C } = useTheme();
  const { api, me, meta, signedIn } = useApp(), p = useLocalSearchParams<{ view?: string }>(), [chosen, setView] = useState<FeedView | undefined>(p.view && p.view in FEED_VIEW ? p.view as FeedView : undefined), view: FeedView = chosen ?? (signedIn && meta.features.feed_personal ? "for_you" : "all"), [show, setShow] = useState<string>(), [country, setCountry] = useState<string | null>(null), [filters, setFilters] = useState(false);
  const path = `/feed${query(feedQuery({ view, show, country: country ?? undefined }))}`, closed = view !== "all" && signedIn === false, [older, setOlder] = useState<{ of?: Row; items: Row[]; next?: string | null; busy?: boolean }>({ items: [] }), first = useLoad<Row>(closed ? null : path, true, !older.items.length), more = older.of && older.of === first.data ? older : { items: [] as Row[], next: first.data?.next, busy: false };
  const cards: Row[] = [...new Map([...(first.data?.items ?? []), ...more.items].map((c: Row) => [c.key, c])).values()];
  const next = async () => {
    const of = first.data; if (!of || !more.next || more.busy) return;
    setOlder({ ...more, of, busy: true });
    try { const r = await api<Row>(`${path}${path.includes("?") ? "&" : "?"}cursor=${more.next}`); setOlder({ of, items: [...more.items, ...r.items], next: r.next }); } catch { setOlder({ ...more, of, busy: false }); }
  };
  const pick = (on: boolean, label: string, press: () => void) => <Btn key={label} small kind={on ? "main" : "line"} selected={on} onPress={press}>{label}</Btn>;
  const head = <View style={{ gap: 12, paddingBottom: 12 }}><View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>{Object.entries(FEED_VIEW).map(([k, l]) => pick(view === k, l, () => setView(k as FeedView)))}<Btn small onPress={() => setFilters(!filters)}>{filters ? "Close filters" : show || country ? "Filters on" : "Filters"}</Btn></View>
    {filters && <><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>{pick(!show, "All kinds", () => setShow(undefined))}{feedShows(meta.features).map((k) => pick(show === k, FEED_SHOW[k], () => setShow(k)))}</ScrollView><Choose label="Country" none="All countries" value={country} options={AFRICAN_COUNTRIES().map((c) => ({ ...c, icon: flagEmoji(c.value) }))} onChange={(c) => setCountry(c || null)} /></>}
    {first.old && <Note tone="warn">You are offline. This is a saved copy.</Note>}{view === "for_you" && first.data?.you && !(first.data.you.country_code && (first.data.you.topics || first.data.you.sectors)) && <><Note title="Tell us what interests you">Choose your topics, and the posts that fit you come first.</Note><Btn small onPress={() => router.push("/account/feed")}>Choose now</Btn></>}</View>;
  const none = closed ? <SignInFirst why={view === "following" ? "Follow merchants, and their new posts are here." : "Sign in and choose your topics. The feed gets better the more you use it."} /> : <From from={first}>{() => view === "following" ? <View style={{ gap: 12 }}><P soft>{first.data?.you?.follows ? "Nothing new from the merchants you follow." : "You don’t follow anyone yet. Open a merchant’s page and press Follow."}</P>{meta.features.companies && <Btn onPress={() => go("/companies")}>Find merchants</Btn>}</View> : <P soft>Nothing here yet. Try another kind or country.</P>}</From>;
  return <><Stack.Screen options={{ title: "News feed" }} /><FlatList data={closed ? [] : cards} keyExtractor={(c) => c.key} renderItem={({ item, index }) => <View style={{ gap: 12, paddingBottom: 12 }}>{index === 3 && first.data?.sponsor && <Note tone="gold" title={`Sponsored by ${first.data.sponsor.sponsor}`}><P bold>{first.data.sponsor.title}</P><P>{first.data.sponsor.body}</P><Btn small onPress={() => go(first.data!.sponsor.url)}>Open</Btn></Note>}<Post c={item} mine={!!me?.organisations.some((o: Row) => o.id === item.merchant?.id)} /></View>} ListHeaderComponent={head} ListEmptyComponent={none} onEndReached={next} onEndReachedThreshold={0.6}
    ListFooterComponent={cards.length && !closed ? <P soft style={{ textAlign: "center", paddingVertical: 12 }}>{more.busy ? "Loading…" : more.next ? "" : "You have seen everything that is open now."}</P> : undefined} style={{ backgroundColor: C.page }} contentContainerStyle={{ padding: 16, paddingBottom: 40, width: "100%", maxWidth: NARROW, alignSelf: "center" }} refreshControl={<RefreshControl refreshing={first.busy && !!first.data} onRefresh={() => { setOlder({ items: [] }); first.reload(); }} />} /></>;
}
