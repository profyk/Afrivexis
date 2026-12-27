import Ionicons from "@expo/vector-icons/Ionicons";
import * as WebBrowser from "expo-web-browser";
import { router, Stack, type Href } from "expo-router";
import { Children, useEffect, useState, type ReactNode } from "react";
import { ActivityIndicator, Alert, FlatList, Image, KeyboardAvoidingView, Linking, Modal, Platform, Pressable, RefreshControl, ScrollView, Share, Text, TextInput, useWindowDimensions, View, type TextStyle, type ViewStyle } from "react-native";
import { SafeAreaInsetsContext, useSafeAreaInsets } from "react-native-safe-area-context";
import { findCountry, flagEmoji, blocks, categoryLook, clean, daysLeft, missing, STATUS, words, type Field, type Look, type Option, type Row, type Tone } from "@afrivexis/shared";
import { SITE } from "./env";
import { useAct, useApp, useLoad } from "./app";
import { demo, supabase } from "./supabase";
import { useTheme } from "./theme";

export function P({ children, soft, bold, style, lines }: { children: ReactNode; soft?: boolean; bold?: boolean; style?: TextStyle; lines?: number }) { const { s } = useTheme(); return <Text style={[bold ? s.bold : soft ? s.soft : s.body, style]} numberOfLines={lines}>{children}</Text>; }
export function H1({ children }: { children: ReactNode }) { const { s } = useTheme(); return <Text accessibilityRole="header" style={s.h1}>{children}</Text>; }
export function H2({ children }: { children: ReactNode }) { const { s } = useTheme(); return <Text accessibilityRole="header" style={[s.h2, { marginTop: 8 }]}>{children}</Text>; }
export function Badge({ tone = "plain", children }: { tone?: Tone; children: ReactNode }) { const { TONE } = useTheme(); return <Text style={{ alignSelf: "flex-start", color: TONE[tone][0], backgroundColor: TONE[tone][1], fontSize: 13, fontWeight: "600", paddingHorizontal: 8, paddingVertical: 2, borderRadius: 5, overflow: "hidden" }}>{children}</Text>; }
export const Status = ({ value }: { value: string }) => <Badge tone={STATUS[value]?.tone}>{STATUS[value]?.label ?? words(value)}</Badge>;
export const Closing = ({ at }: { at?: string | null }) => { const d = daysLeft(at); return <Badge tone={!d ? "plain" : d.past ? "plain" : d.soon ? "warn" : "info"}>{d?.text ?? "No closing date given"}</Badge>; };
export function Note({ title, children, tone = "info" }: { title?: string; children?: ReactNode; tone?: Tone }) { const { TONE } = useTheme(); return <View style={{ backgroundColor: TONE[tone][1], borderRadius: 10, padding: 14, gap: 4 }}>{title && <P bold>{title}</P>}{typeof children === "string" ? <P>{children}</P> : children}</View>; }
export const open = (url: string) => demo && (Platform.OS === "web" || url.startsWith(SITE) || url.includes("demo.test")) ? demo.demoNote(url.startsWith(SITE) ? "This page is on the website, which is not part of this test version." : url.includes("demo.test") ? "A real notice opens its official page here. This one is made up." : `The installed app opens ${new URL(url).hostname} here.`)
  : /^https?:/.test(url) ? WebBrowser.openBrowserAsync(url) : /^(mailto|tel|sms):/.test(url) ? Linking.openURL(url) : Promise.resolve();
export const web = (path: string) => open(SITE + path);
/** Links from the API are website paths. Those with a screen here open here, the rest open the website. */
export function go(path: string) {
  if (/^https?:/.test(path)) return void open(path);
  if (/^\/(opportunities|companies|learn|messages|journey)\/[^/]+$/.test(path)) return router.push(path as Href);
  if (/^\/sectors(\/[a-z0-9_]+)?$/.test(path)) return router.push(path.replace("/sectors", "/industries") as Href);
  if (path.startsWith("/impact") && !path.includes("mentors") && !path.includes("skills") && !path.includes("ideas")) return router.push("/journey");
  if (/^\/feed(\?|$)/.test(path)) return router.push(path as Href);
  if (path === "/portal/posts") return router.navigate("/posts");
  if (path === "/portal/post") return router.navigate("/post");
  if (path.startsWith("/portal/investors")) return router.navigate("/investor");
  if (path === "/companies") return router.push("/companies");
  if (path === "/messages") return router.push("/messages");
  if (path === "/account/saved") return router.push("/account/saved");
  if (path === "/account/security") return router.push("/account/security");
  if (/^\/orgs\/[^/]+\/matches$/.test(path)) return router.push(path.replace(/\/matches$/, "?show=matches") as Href);
  if (/^\/orgs\/[^/]+\/(partners|needs|supply)$/.test(path)) return router.push(path as Href);
  if (path === "/account/profile" || path === "/account/feed" || path === "/account/notifications" || /^\/opportunities(\?|$)/.test(path)) return router.push(path as Href);
  void web(path);
}
type Kind = "main" | "line" | "bad" | "gold";
export function Btn({ children, onPress, kind = "line", busy, small, selected }: { children: ReactNode; onPress: () => void; kind?: Kind; busy?: boolean; small?: boolean; selected?: boolean }) {
  const { C } = useTheme();
  const [bg, fg, border] = { main: [C.main, C.white, C.main], gold: [C.gold, C.onGold, C.gold], line: [C.surface, C.head, C.edge], bad: [C.surface, C.bad, C.bad] }[kind];
  return <Pressable accessibilityRole="button" aria-disabled={busy} aria-busy={busy} aria-selected={selected} disabled={busy} onPress={onPress} hitSlop={small ? 6 : 0} style={({ pressed }) => ({ backgroundColor: bg, borderColor: border, borderWidth: 1, borderRadius: 8, minHeight: small ? 38 : 48, paddingHorizontal: small ? 12 : 18, alignItems: "center", justifyContent: "center", alignSelf: small ? "flex-start" : "stretch", opacity: busy ? 0.6 : pressed ? 0.8 : 1 })}><Text style={{ color: fg, fontWeight: "600", fontSize: small ? 15 : 16, textAlign: "center" }}>{busy ? "Working…" : children}</Text></Pressable>;
}
export function Act({ run, done, children, kind, small, confirm }: { run: () => Promise<unknown>; done?: string; children: ReactNode; kind?: Kind; small?: boolean; confirm?: { title: string; text?: string; yes: string } }) {
  const { act, busy } = useAct(), [asking, setAsking] = useState(false), start = () => act(run, done);
  return <><Btn kind={kind} small={small} busy={busy} onPress={() => !confirm ? start() : Platform.OS === "web" ? setAsking(true) : Alert.alert(confirm.title, confirm.text, [{ text: "Cancel", style: "cancel" }, { text: confirm.yes, style: "destructive", onPress: start }])}>{children}</Btn>{confirm && <Sheet open={asking} onClose={() => setAsking(false)} title={confirm.title}>{confirm.text && <P>{confirm.text}</P>}<Btn kind="bad" onPress={() => { setAsking(false); void start(); }}>{confirm.yes}</Btn><Btn onPress={() => setAsking(false)}>Cancel</Btn></Sheet>}</>;
}
/** Pictures wait for a tap, because data costs money. Videos open on the website, which has the players. */
export function Gallery({ media, page }: { media?: Row[]; page: string }) {
  const { s } = useTheme(), [show, setShow] = useState(false), pictures = media?.filter((m) => m.kind === "picture") ?? [], videos = media?.filter((m) => m.kind === "video") ?? [], kb = Math.round(pictures.reduce((n, p) => n + p.small_bytes, 0) / 1000);
  return <>{!!pictures.length && (show ? pictures.map((p) => <View key={p.id} style={{ gap: 4 }}><Image source={{ uri: p.small }} accessibilityLabel={p.about} alt={p.about} resizeMode="contain" style={{ width: "100%", aspectRatio: p.width / p.height, maxHeight: 420, borderRadius: 10 }} /><Text style={s.soft}>{p.about}</Text></View>) : <Btn onPress={() => setShow(true)}>{`Show ${pictures.length === 1 ? "the picture" : `${pictures.length} pictures`} (${Math.max(1, kb)} KB)`}</Btn>)}
    {!!videos.length && <Btn onPress={() => void web(page)}>{videos.length === 1 ? "Watch the video on the website" : `Watch ${videos.length} videos on the website`}</Btn>}</>;
}
/** The coloured square with an icon or initials. It only decorates, so the words beside it must say the same. */
export function Tile({ icon, text, look = "navy", size = 44 }: { icon?: string; text?: string; look?: Look; size?: number }) { const { TILE } = useTheme(); return <View aria-hidden importantForAccessibility="no-hide-descendants" accessibilityElementsHidden style={{ width: size, height: size, borderRadius: 10, backgroundColor: TILE[look][1], alignItems: "center", justifyContent: "center" }}>{icon ? <Ionicons name={icon as keyof typeof Ionicons.glyphMap} size={size / 2} color={TILE[look][0]} /> : <Text style={{ color: TILE[look][0], fontSize: size * 0.36, fontWeight: "700" }}>{text}</Text>}</View>; }
/** The woven band, the same as on the website. */
export function Weave() { const { C } = useTheme(); return <View aria-hidden style={{ height: 14, flexDirection: "row", overflow: "hidden", backgroundColor: C.navy }}>{[0, 1, 2].map((i) => <Image key={i} source={require("../assets/band.png")} style={{ width: 1120, height: 14 }} accessibilityElementsHidden importantForAccessibility="no" alt="" />)}</View>; }
export function Tap({ onPress, children, label, icon, look }: { onPress: () => void; children: ReactNode; label?: string; icon?: string; look?: Look }) { const { C, s } = useTheme(); return <Pressable accessibilityRole="link" accessibilityLabel={label} onPress={onPress} style={({ pressed }) => [s.item, icon ? { flexDirection: "row", alignItems: "center", gap: 12 } : null, pressed && { backgroundColor: C.mist }]}>{icon ? <><Tile icon={icon} look={look} /><View style={{ flex: 1, gap: 4 }}>{children}</View></> : children}</Pressable>; }
/** `column` puts the picture above the words. */
export function Card({ onPress, tile, children, style, column }: { onPress: () => void; tile?: ReactNode; children: ReactNode; style?: ViewStyle; column?: boolean }) { const { C, s } = useTheme(); return <Pressable accessibilityRole="link" onPress={onPress} style={({ pressed }) => [s.card, column && { flexDirection: "column" }, style, pressed && { borderColor: C.gold, backgroundColor: C.mist }]}>{tile}<View style={[{ gap: 4 }, !column && { flex: 1 }]}>{children}</View></Pressable>; }
export function LinkText({ to, children }: { to: string; children: ReactNode }) { const { s } = useTheme(); return <Text accessibilityRole="link" style={s.link} onPress={() => go(to)}>{children}</Text>; }
export const share = (title: string, path: string) => demo && Platform.OS === "web" ? demo.demoNote("The installed app opens your phone’s share menu here.") : Share.share({ message: demo ? title : `${title}\n${SITE}${path}` });
export function Facts({ items }: { items: [string, ReactNode][] }) { const { s } = useTheme(); return <View>{items.filter(([, v]) => v !== null && v !== undefined && v !== "" && v !== false).map(([k, v]) => <View key={k} style={[s.item, { gap: 0 }]}><P soft>{k}</P>{typeof v === "string" || typeof v === "number" ? <P>{v}</P> : v}</View>)}</View>; }

type Loaded<X> = ReturnType<typeof useLoad<X>>;
/** `wait` shows while the first answer is on its way. */
export function From<X>({ from, children, wait }: { from: Loaded<X>; children: (d: X) => ReactNode; wait?: ReactNode }) {
  const { C } = useTheme();
  const { t } = useApp();
  if (from.data) return <>{from.old && <Note tone="warn">You are offline. This is a saved copy.</Note>}{children(from.data)}</>;
  if (from.error) return <View style={{ gap: 12, paddingVertical: 24 }}><P>{from.error.message}</P><Btn onPress={from.reload}>{t("act.try_again")}</Btn></View>;
  if (wait) return wait;
  return <View accessibilityLabel="Loading" style={{ paddingVertical: 40 }}><ActivityIndicator color={C.head} /></View>;
}
/** The bar on every screen of the test version, so nobody takes its records for real ones. It covers the top edge, so the screens below need no space for it. */
export function DemoFrame({ children }: { children: ReactNode }) {
  const { C } = useTheme();
  const e = useSafeAreaInsets();
  if (!demo) return children;
  return <><View style={{ backgroundColor: C.gold, paddingTop: e.top + 5, paddingBottom: 5, paddingHorizontal: 12 }}><Text style={{ color: C.onGold, fontSize: 13, fontWeight: "600", textAlign: "center" }}>Test version. Everything here is made up.</Text></View><SafeAreaInsetsContext.Provider value={{ ...e, top: 0 }}>{children}</SafeAreaInsetsContext.Provider></>;
}
/** Words stay in a narrow column that is easy to read. Cards use the width of a tablet. */
export const NARROW = 720, WIDE = 1040;
/** Cards side by side when there is room: `tablet` is how many fit in a row on a tablet, `phone` on a phone. */
export function useColumns(tablet: number, phone = 1) { const { width } = useWindowDimensions(), n = width < 700 ? phone : tablet; return { n, size: Math.floor((Math.min(width, width < 700 ? NARROW : WIDE) - 32 - 10 * (n - 1)) / n) }; }
export function Grid({ children, tablet, phone }: { children: ReactNode; tablet: number; phone?: number }) {
  const { size } = useColumns(tablet, phone);
  return <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 10 }}>{Children.toArray(children).map((x, i) => <View key={i} style={{ width: size }}>{x}</View>)}</View>;
}
/** `top` goes edge to edge above the page. `wide` is for a page of cards. */
export function Screen({ title, children, from, bottom, top, wide }: { title: string; children: ReactNode; from?: { reload: () => void; busy: boolean }; bottom?: ReactNode; top?: ReactNode; wide?: boolean }) {
  const { C, s } = useTheme();
  const e = useSafeAreaInsets();
  return <KeyboardAvoidingView style={{ flex: 1, backgroundColor: C.page }} behavior={Platform.OS === "ios" ? "padding" : undefined} keyboardVerticalOffset={90}><Stack.Screen options={{ title }} /><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: 16 + e.bottom }} refreshControl={from && <RefreshControl refreshing={from.busy} onRefresh={from.reload} />}>{top}<View style={[s.page, { width: "100%", maxWidth: wide ? WIDE : NARROW, alignSelf: "center" }]}>{children}</View></ScrollView>{bottom}</KeyboardAvoidingView>;
}
/** A long list that loads the next page when someone nears the end. */
export function Pages({ path, row, empty, head, keep, cards }: { path: string; row: (x: Row) => ReactNode; empty: string; head?: ReactNode; keep?: boolean; cards?: boolean }) {
  const { C } = useTheme();
  const { n, size } = useColumns(cards ? 2 : 1), { api } = useApp(), [more, setMore] = useState<{ from?: Row; items: Row[]; page: number; busy?: boolean }>({ items: [], page: 1 }), first = useLoad<Row>(path, keep, more.page === 1); // a long list keeps its place
  const extra = more.from === first.data ? more : { items: [] as Row[], page: 1, busy: false }, all: Row[] = [...(first.data?.items ?? []), ...extra.items];
  const next = async () => {
    const d = first.data; if (!d || extra.busy || extra.page * d.size >= d.total) return;
    setMore({ ...extra, from: d, busy: true });
    try { const r = await api(`${path}${path.includes("?") ? "&" : "?"}page=${extra.page + 1}`); setMore({ from: d, items: [...extra.items, ...r.items], page: extra.page + 1 }); } catch { setMore({ ...extra, from: d, busy: false }); }
  };
  return <FlatList key={n} numColumns={n} columnWrapperStyle={n > 1 ? { gap: 10 } : undefined} data={all} keyExtractor={(x) => x.id} renderItem={({ item }) => cards ? <View style={{ width: size, marginTop: 10 }}>{row(item)}</View> : <>{row(item)}</>} onEndReached={next} onEndReachedThreshold={0.6} keyboardShouldPersistTaps="handled" style={{ backgroundColor: C.page }} contentContainerStyle={{ padding: 16, paddingBottom: 40, width: "100%", maxWidth: cards ? WIDE : NARROW, alignSelf: "center" }} refreshControl={<RefreshControl refreshing={first.busy && !!first.data} onRefresh={first.reload} />} ListHeaderComponent={<View style={{ gap: 12 }}>{head}{first.old && <Note tone="warn">You are offline. This is a saved copy.</Note>}</View>} ListEmptyComponent={<From from={first}>{() => <P soft style={{ paddingVertical: 24 }}>{empty}</P>}</From>} ListFooterComponent={extra.busy ? <ActivityIndicator color={C.head} style={{ margin: 20 }} /> : undefined} />;
}
export function Prose({ children }: { children: string }) {
  const { C, s } = useTheme();
  const line = (x: string) => x.split(/(\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\))/).map((p, i) => { const b = /^\*\*(.+)\*\*$/.exec(p), l = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(p); return b ? <Text key={i} style={{ fontWeight: "600" }}>{b[1]}</Text> : l ? <Text key={i} accessibilityRole="link" style={s.link} onPress={() => go(l[2])}>{l[1]}</Text> : p; });
  return <View style={{ gap: 12 }}>{blocks(children).map((b, i) => b.kind === "heading" ? <H2 key={i}>{b.text}</H2> : b.kind === "quote" ? <View key={i} style={{ borderLeftWidth: 1, borderColor: C.soft, paddingLeft: 14 }}><P>{line(b.text)}</P></View>
    : b.kind === "list" ? <View key={i} style={{ gap: 6 }}>{b.items.map((x, j) => <View key={j} style={{ flexDirection: "row", gap: 8 }}><P>{x.mark}</P><P style={{ flex: 1 }}>{line(x.text)}</P></View>)}</View>
    : b.kind === "table" ? <View key={i}>{b.rows.map((r, j) => <View key={j} style={s.item}>{r.map((c, k) => k ? <P key={k}><Text style={{ color: C.soft }}>{`${b.head[k]}: `}</Text>{line(c)}</P> : <P key={k} bold>{line(c)}</P>)}</View>)}</View> : <P key={i}>{line(b.text)}</P>)}</View>;
}

export function Sheet({ open: on, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const { C, s } = useTheme();
  const e = useSafeAreaInsets();
  return <Modal visible={on} animationType="slide" transparent onRequestClose={onClose}><KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={{ flex: 1, justifyContent: "flex-end", backgroundColor: "rgba(4,14,40,.55)" }}><View accessibilityViewIsModal style={{ width: "100%", maxWidth: 640, alignSelf: "center", backgroundColor: C.surface, borderTopLeftRadius: 14, borderTopRightRadius: 14, maxHeight: "90%", paddingBottom: e.bottom }}><View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", padding: 16 }}><Text accessibilityRole="header" style={[s.h2, { flex: 1 }]}>{title}</Text><Text accessibilityRole="button" onPress={onClose} style={[s.link, { padding: 6 }]}>Close</Text></View><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: 16, paddingTop: 0, gap: 14 }}>{children}</ScrollView></View></KeyboardAvoidingView></Modal>;
}
export function Choose({ label, value, options, onChange, none }: { label: string; value?: string | null; options: Option[]; onChange: (v: string | null) => void; none?: string }) {
  const { s } = useTheme();
  const { C } = useTheme(), [on, set] = useState(false), [q, setQ] = useState(""), many = options.length > 15, all: Option[] = q ? findCountry(options, q) : none ? [{ value: "", label: none }, ...options] : options, now = options.find((o) => o.value === value), named = (o: Option) => o.icon ? `${o.icon}  ${o.label}` : o.label;
  return <><Pressable accessibilityRole="button" accessibilityLabel={`${label}: ${options.find((o) => o.value === value)?.label ?? none ?? "not chosen"}`} onPress={() => { setQ(""); set(true); }} style={[s.input, { flexDirection: "row", justifyContent: "space-between", alignItems: "center" }]}><P lines={1} style={{ flex: 1 }}>{now ? named(now) : none ?? "Choose one"}</P><P soft>▾</P></Pressable><Sheet open={on} onClose={() => set(false)} title={label}>{many && <TextInput accessibilityLabel={`Find in ${label}`} style={s.input} placeholder="Type to find it" placeholderTextColor={C.hint} autoCorrect={false} value={q} onChangeText={setQ} />}{!all.length && <P soft>Nothing has this name. Check the spelling.</P>}{all.map((o) => <Pressable key={o.value} accessibilityRole="radio" accessibilityLabel={o.label} aria-checked={(value ?? "") === o.value} onPress={() => { onChange(o.value || null); set(false); }} style={s.item}><P bold={(value ?? "") === o.value}>{named(o)}</P></Pressable>)}</Sheet></>;
}
export function Check({ on, onChange, children }: { on: boolean; onChange: (v: boolean) => void; children: ReactNode }) { const { C } = useTheme(); return <Pressable accessibilityRole="checkbox" aria-checked={on} onPress={() => onChange(!on)} style={{ flexDirection: "row", gap: 12, alignItems: "flex-start", paddingVertical: 8 }}><View style={{ width: 24, height: 24, borderRadius: 5, borderWidth: 2, borderColor: C.tick, backgroundColor: on ? C.tick : C.surface, alignItems: "center", justifyContent: "center" }}>{on && <Text style={{ color: C.surface, fontWeight: "700" }}>✓</Text>}</View><View style={{ flex: 1 }}>{typeof children === "string" ? <P>{children}</P> : children}</View></Pressable>; }
/** The website and the app share the same field lists, so both ask the same questions. */
export function Form({ fields, start = {}, send, submit = "Save", done }: { fields: Field[]; start?: Row; send: (v: Row) => Promise<unknown>; submit?: string; done?: string }) {
  const { C, s } = useTheme();
  const { meta } = useApp(), { act, busy } = useAct(), [v, setV] = useState<Row>(start), [errors, setErrors] = useState<Record<string, string>>({});
  const set = (k: string, x: unknown) => { setV((o) => ({ ...o, [k]: x, ...(k === "country_code" && { region_id: null }) })); setErrors((o) => { const n = { ...o }; delete n[k]; return n; }); };
  const list = (f: Field): Option[] => f.kind === "country" || f.kind === "countries" ? meta.countries.filter((c: Row) => !f.joining || c.status !== "paused").map((c: Row) => ({ value: c.code, label: c.name, icon: flagEmoji(c.code) })) : f.kind === "region" ? meta.regions.filter((r: Row) => r.country_code === (v.country_code ?? "ZA")).map((r: Row) => ({ value: r.id, label: r.name })) : f.kind === "sector" || f.kind === "sectors" ? meta.sectors.map((x: Row) => ({ value: x.id, label: x.name })) : f.optionsFor?.(v) ?? f.options ?? [];
  return <View style={{ gap: 16 }}>{fields.filter((f) => (!f.when || f.when(v)) && (f.kind !== "region" || list(f).length)).map((f) => { const x = v[f.name], many: string[] = x ?? []; return <View key={f.name} style={{ gap: 6 }}>{f.kind === "check" ? <Check on={!!x} onChange={(y) => set(f.name, y)}>{f.label}</Check> : <><P bold>{f.label}{!f.required && <Text style={{ fontWeight: "400", color: C.soft }}> (optional)</Text>}</P>{f.help && <P soft>{f.help}</P>}
    {["select", "country", "region", "sector"].includes(f.kind ?? "") ? <Choose label={f.label} value={x} options={list(f)} none={f.required ? undefined : "Not chosen"} onChange={(y) => set(f.name, y)} /> : f.kind === "countries" ? <View style={{ gap: 8 }}><Choose label={f.label} options={list(f).filter((o) => !many.includes(o.value))} none={many.length ? "Add another country" : "Choose a country"} onChange={(y) => y && set(f.name, [...many, y])} />{!!many.length && <View style={s.row}>{list(f).filter((o) => many.includes(o.value)).map((o) => <Btn key={o.value} small onPress={() => set(f.name, many.filter((y) => y !== o.value))}>{`Remove ${o.label}`}</Btn>)}</View>}</View> : ["many", "sectors"].includes(f.kind ?? "") ? <View style={s.row}>{list(f).map((o) => { const on = many.includes(o.value); return <Pressable key={o.value} accessibilityRole="checkbox" aria-checked={on} onPress={() => set(f.name, on ? many.filter((y) => y !== o.value) : [...many, o.value])} style={{ borderWidth: 1, borderColor: on ? C.tick : C.edge, backgroundColor: on ? C.sky : C.surface, borderRadius: 8, paddingHorizontal: 12, paddingVertical: 10 }}><P bold={on}>{o.label}</P></Pressable>; })}</View>
      : <TextInput accessibilityLabel={f.label} style={[s.input, f.kind === "long" && { minHeight: 120, textAlignVertical: "top" }, errors[f.name] ? { borderColor: C.bad, borderWidth: 2 } : null]} multiline={f.kind === "long"} secureTextEntry={f.kind === "password"} keyboardType={f.kind === "email" ? "email-address" : f.kind === "number" || f.kind === "money" ? "decimal-pad" : f.kind === "tel" ? "phone-pad" : f.kind === "url" ? "url" : "default"} autoCapitalize={["email", "url", "password"].includes(f.kind ?? "") ? "none" : "sentences"} autoCorrect={!["email", "url", "password"].includes(f.kind ?? "")} placeholder={f.kind === "date" ? "2027-01-31" : f.placeholder} placeholderTextColor={C.hint} maxLength={f.max} value={String(x ?? "")} onChangeText={(y) => set(f.name, y)} />}</>}{errors[f.name] && <Text accessibilityLiveRegion="polite" style={[s.bold, { color: C.bad }]}>{errors[f.name]}</Text>}</View>; })}
    <Btn kind="main" busy={busy} onPress={() => { const e = missing(fields, v); setErrors(e); if (!Object.keys(e).length) void act(() => send(clean(fields, v)), done); }}>{submit}</Btn></View>;
}
export function FormBtn({ label, title, kind, small, fields, start, send, submit, done }: { label: string; title?: string; kind?: Kind; small?: boolean; fields: Field[]; start?: Row; send: (v: Row) => Promise<unknown>; submit?: string; done?: string }) {
  const [on, set] = useState(false);
  return <><Btn kind={kind} small={small} onPress={() => set(true)}>{label}</Btn><Sheet open={on} onClose={() => set(false)} title={title ?? label}><Form fields={fields} start={start} submit={submit} done={done} send={async (v) => { await send(v); set(false); }} /></Sheet></>;
}
const REASON = [["scam", "It looks like a scam"], ["outdated", "It is out of date"], ["inaccurate", "Something is wrong"], ["abuse", "It is abusive"], ["spam", "It is spam"], ["privacy", "It shows private information"], ["other", "Something else"]].map(([value, label]) => ({ value, label }));
export function Report({ type, id }: { type: string; id: string }) {
  const { api, signedIn, t } = useApp();
  return !signedIn ? null : <FormBtn small label={t("act.report")} title="What is wrong?" fields={[{ name: "reason", label: "Reason", kind: "select", required: true, options: REASON }, { name: "details", label: "What did you see?", kind: "long" }]} submit="Send report" done="Thank you. A person will look at this." send={(v) => api("/reports", { method: "POST", body: { ...v, target_type: type, target_id: id } })} />;
}
export function OppRow({ o, why }: { o: Row; why?: string }) { const { s } = useTheme(); return <Card style={{ flexGrow: 1 }} tile={<Tile {...categoryLook(o.category)} />} onPress={() => router.push(`/opportunities/${o.id}`)}><P bold>{o.title}</P><P soft lines={1}>{[o.buyer_name, o.location ?? o.country_code].filter(Boolean).join(", ")}</P>{why && <P soft>{why}</P>}<View style={s.row}><Closing at={o.closes_at} /><Status value={o.official ? "official" : o.status} /></View></Card>; }
export const SignInFirst = ({ why }: { why: string }) => <View style={{ gap: 12, paddingVertical: 16 }}><P>{why}</P><Btn kind="main" onPress={() => router.push("/sign-in")}>Sign in</Btn><Btn onPress={() => router.push("/sign-up")}>Join free</Btn></View>;

/** Messages at the bottom of the screen, and the "confirm it is you" step. */
export function Overlay() {
  const { C } = useTheme();
  const { toast, asking, answered, me } = useApp(), e = useSafeAreaInsets(), [factor, setFactor] = useState<string | null>(null);
  useEffect(() => { if (asking) supabase.auth.mfa.listFactors().then(({ data }) => setFactor(data?.totp[0]?.id ?? null)); }, [asking]);
  return <><Sheet open={!!asking} onClose={() => answered(false)} title="Please confirm it is you"><Form key={factor ?? "password"} submit="Confirm" fields={[{ name: "value", label: factor ? "Six-digit code" : "Your password", kind: factor ? "text" : "password", required: true }]} send={async ({ value }) => { const { error } = factor ? await supabase.auth.mfa.challengeAndVerify({ factorId: factor, code: value.trim() }) : await supabase.auth.signInWithPassword({ email: me!.email, password: value }); if (error) throw error; answered(true); }} /></Sheet>
    {toast && <View pointerEvents="none" style={{ position: "absolute", left: 16, right: 16, bottom: e.bottom + 72, alignItems: "center" }}><Text accessibilityLiveRegion="assertive" accessibilityRole="alert" style={{ backgroundColor: toast.bad ? C.alert : C.main, color: C.white, fontSize: 16, fontWeight: "600", padding: 14, borderRadius: 10, overflow: "hidden", maxWidth: 520 }}>{toast.text}</Text></View>}</>;
}
/** A small choice in a row of choices. */
export function Chip({ on, onPress, children }: { on: boolean; onPress: () => void; children: string }) { const { C } = useTheme(); return <Pressable accessibilityRole="button" aria-selected={on} onPress={onPress} style={({ pressed }) => ({ minHeight: 44, paddingHorizontal: 14, borderRadius: 22, borderWidth: 1, justifyContent: "center", borderColor: on ? C.main : C.edge, backgroundColor: on ? C.main : C.surface, opacity: pressed ? 0.8 : 1 })}><Text style={{ color: on ? C.white : C.ink, fontSize: 15, fontWeight: "600" }}>{children}</Text></Pressable>; }
