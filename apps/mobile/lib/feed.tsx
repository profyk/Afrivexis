import { router } from "expo-router";
import { useState } from "react";
import { Platform, Pressable, Share, Text, View } from "react-native";
import { ago, feedFacts, feedFrom, feedLabel, feedLook, feedNotice, feedSave, feedShare, feedSignal, isOutside, plural, WHY_NEW, type Row } from "@afrivexis/shared";
import { SITE } from "./env";
import { useAct, useApp } from "./app";
import { demo } from "./supabase";
import { Badge, Btn, go, P, Report, Sheet, Tile } from "./ui";
import { useTheme } from "./theme";

/** One card of the news feed. Pictures wait on the page itself, because data costs money. */
export function FeedCard({ c, children, onOpen }: { c: Row; children?: React.ReactNode; onOpen?: () => void }) {
  const { C, s } = useTheme(), label = feedNotice(c), facts = feedFacts(c);
  return <View style={[s.card, { flexDirection: "column", alignItems: "stretch", gap: 10 }]}><Pressable accessibilityRole="link" accessibilityLabel={`${feedLabel(c)}: ${c.title}`} accessibilityHint={isOutside(c) ? `Opens at ${c.source}` : undefined} onPress={() => { onOpen?.(); go(c.link); }} style={({ pressed }) => ({ gap: 8, opacity: pressed ? 0.7 : 1 })}>
    <View style={{ flexDirection: "row", gap: 12, alignItems: "center" }}><Tile {...feedLook(c)} /><View style={{ flex: 1 }}><P bold>{feedLabel(c)}</P><P soft lines={2}>{[feedFrom(c), ago(c.at)].filter(Boolean).join(" · ")}</P></View></View>
    {label && <Badge tone={label.tone}>{label.text}</Badge>}<Text style={[s.bold, { fontSize: 18, lineHeight: 24 }]}>{c.title}</Text>{!!c.text && <P lines={3}>{c.text}</P>}{!!facts.length && <P bold style={{ fontSize: 15 }}>{facts.join("  ·  ")}</P>}{isOutside(c) && <P soft>{`Opens at ${c.source}. We did not write it.`}</P>}</Pressable>{children && <View style={{ borderTopWidth: 1, borderColor: C.line, paddingTop: 8 }}>{children}</View>}</View>;
}
/** A card with what people can do with it. Hiding leaves a line behind, so one wrong press is easy to undo. */
export function Post({ c, mine }: { c: Row; mine?: boolean }) {
  const { s } = useTheme(), { api, signedIn, t, meta } = useApp(), { act, busy } = useAct(), [now, set] = useState<Row>({}), [open, setOpen] = useState(false), [gone, setGone] = useState<"" | "post" | "merchant">("");
  const x: Row = { ...c, ...now }, m = c.merchant, follows = now.following ?? m?.following;
  const hide = (what: "post" | "merchant") => { setOpen(false); void act(async () => { await api("/feed/marks", { method: "PUT", body: { kind: what === "post" ? c.kind : "merchant", item_id: what === "post" ? c.id : m.id, mark: "hidden" } }); setGone(what); }); };
  if (gone) return <View style={[s.card, { flexDirection: "column", alignItems: "flex-start", gap: 8 }]}><P>{gone === "post" ? "You won’t see this post again." : `You won’t see posts from ${m.name}.`}</P><Btn small busy={busy} onPress={() => void act(async () => { await api(`/feed/marks/hidden/${gone === "post" ? `${c.kind}/${c.id}` : `merchant/${m.id}`}`, { method: "DELETE" }); setGone(""); })}>Undo</Btn></View>;
  const noticed = (what: "opened" | "shared") => { if (signedIn && meta.features.feed_personal) { const [path, body] = feedSignal(c, what); void api(path, { method: "POST", body }).catch(() => null); } };
  const save = () => signedIn ? void act(async () => { const [path, method, body] = feedSave(x); await api(path, { method, body }); set({ ...now, saved: !x.saved }); }, x.saved ? "Removed from your saved list." : "Saved.") : router.push("/sign-in");
  const share = () => { noticed("shared"); return demo && Platform.OS === "web" ? demo.demoNote("The installed app opens your phone’s share menu here.") : void Share.share({ message: demo ? c.title : feedShare(c, SITE) }); };
  const follow = () => { setOpen(false); void act(async () => { await api(`/companies/${m.id}/follow`, { method: follows ? "DELETE" : "PUT" }); set({ ...now, following: !follows }); }, follows ? `You no longer follow ${m.name}.` : `You follow ${m.name}.`); };
  return <FeedCard c={x} onOpen={() => noticed("opened")}><View style={{ gap: 8 }}>{!!x.why?.length && <P soft>{x.why[0]}</P>}<View style={s.row}><Btn small busy={busy} onPress={save}>{x.saved ? t("act.saved") : t("act.save")}</Btn><Btn small onPress={share}>{t("act.share")}</Btn>{signedIn && <Btn small onPress={() => setOpen(true)}>More</Btn>}</View>{!!c.more && m?.page && <Text accessibilityRole="link" style={s.link} onPress={() => go(`/companies/${m.page}`)}>{`${plural(c.more, "more new post")} from ${m.name}`}</Text>}</View>
    <Sheet open={open} onClose={() => setOpen(false)} title={c.title}><View style={{ gap: 4 }}><P bold>Why am I seeing this?</P>{(x.why?.length ? x.why : [WHY_NEW]).map((w: string) => <P key={w}>{w}</P>)}</View><Btn onPress={() => { setOpen(false); router.push("/account/feed"); }}>Change what you see</Btn>{m && !mine && <Btn onPress={follow}>{follows ? `Stop following ${m.name}` : `Follow ${m.name}`}</Btn>}{m?.page && <Btn onPress={() => { setOpen(false); go(`/companies/${m.page}`); }}>{`See ${m.name}`}</Btn>}<Btn onPress={() => hide("post")}>Hide this post</Btn>{m && !mine && <Btn onPress={() => hide("merchant")}>{`Hide everything from ${m.name}`}</Btn>}{isOutside(c) && <Report type="headline" id={c.id} />}</Sheet></FeedCard>;
}
