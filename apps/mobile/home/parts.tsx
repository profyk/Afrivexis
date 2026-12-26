import { useIsFocused } from "expo-router";
import { StatusBar } from "expo-status-bar";
import type { ReactNode } from "react";
import { Image, Text, View, type ImageSourcePropType } from "react-native";
import Ionicons from "@expo/vector-icons/Ionicons";
import type { Look, Row } from "@afrivexis/shared";
import { demo } from "@/lib/supabase";
import { useTheme } from "@/lib/theme";
import { NARROW, P, Tap, Tile, Weave } from "@/lib/ui";

/** White signs of the phone on the navy top. They go back to normal when another screen opens. */
export function OnNavy() { return useIsFocused() ? <StatusBar style={demo ? "dark" : "light"} /> : null; }
/** The navy top of a merchant's or investor's first screen. The picture shows at a glance which account this is. */
export function Banner({ title, text, art }: { title: string; text: string; art: ImageSourcePropType }) {
  const { C, s } = useTheme();
  return <View><View style={{ backgroundColor: C.navy }}><View style={{ flexDirection: "row", width: "100%", maxWidth: NARROW, alignSelf: "center", minHeight: 128, overflow: "hidden" }}><View style={{ flex: 1, padding: 16, paddingTop: 8, gap: 4, justifyContent: "center" }}><Text accessibilityRole="header" style={[s.h1, { color: C.white }]}>{title}</Text><P style={{ color: "#dbe4f5" }}>{text}</P></View><View style={{ width: 112, overflow: "hidden" }}><Image source={art} resizeMode="cover" style={{ position: "absolute", top: 0, left: 0, width: "100%", height: "100%" }} accessibilityIgnoresInvertColors accessibilityElementsHidden importantForAccessibility="no" alt="" /></View></View></View><Weave /></View>;
}
/** A row that leads somewhere: a picture, words, and an arrow. */
export function Go({ icon, look, text, title, line, badges, onPress }: { icon?: string; look?: Look; text?: string; title: string; line?: string; badges?: ReactNode; onPress: () => void }) {
  const { C, s } = useTheme();
  return <Tap onPress={onPress}><View style={{ flexDirection: "row", alignItems: "center", gap: 12, minHeight: 44 }}><Tile icon={icon} text={text} look={look} /><View style={{ flex: 1, gap: 3 }}><P bold>{title}</P>{line && <P soft>{line}</P>}{badges && <View style={s.row}>{badges}</View>}</View><Ionicons name="chevron-forward" size={20} color={C.soft} /></View></Tap>;
}
/** Numbers from the account's own records. A number that is still on its way shows as a dash. */
export function Numbers({ list }: { list: [number | undefined, string][] }) {
  const { C } = useTheme();
  return <View style={{ flexDirection: "row", gap: 10 }}>{list.map(([n, label]) => <View key={label} accessible accessibilityLabel={`${n ?? "Loading"} ${label}`} style={{ flex: 1, backgroundColor: C.mist, borderRadius: 12, padding: 12 }}><Text style={{ fontSize: 24, lineHeight: 30, fontWeight: "700", color: C.head }}>{n ?? "–"}</Text><Text style={{ fontSize: 14, lineHeight: 19, color: C.soft }}>{label}</Text></View>)}</View>;
}
/** Grey shapes in the place of what is on its way, so the page does not jump when it comes. */
export function Soon({ rows = 3 }: { rows?: number }) {
  const { C } = useTheme();
  return <View accessible accessibilityLabel="Loading" style={{ gap: 12 }}>{Array.from({ length: rows }, (_, i) => <View key={i} style={{ flexDirection: "row", gap: 12, alignItems: "center", paddingVertical: 8 }}><View style={{ width: 44, height: 44, borderRadius: 10, backgroundColor: C.sky }} /><View style={{ flex: 1, gap: 8 }}><View style={{ height: 14, borderRadius: 7, width: "75%", backgroundColor: C.sky }} /><View style={{ height: 12, borderRadius: 6, width: "50%", backgroundColor: C.sky }} /></View></View>)}</View>;
}
/** What an investor's page and a business have in common. It compares stated wishes and says nothing about quality. */
export function Fit({ fit }: { fit?: Row }) {
  const { TONE } = useTheme(), line = (list: string[] | undefined, label: string, icon: "checkmark" | "close", colour: string) => !!list?.length && <View style={{ flexDirection: "row", gap: 6, alignItems: "flex-start" }}><Ionicons name={icon} size={20} color={colour} /><P style={{ flex: 1 }}>{`${label}: ${list.map((x) => x.toLowerCase()).join(", ")}`}</P></View>;
  return fit ? <View style={{ gap: 2 }}>{line(fit.fits, "Fits", "checkmark", TONE.good[0])}{line(fit.does_not_fit, "Does not fit", "close", TONE.bad[0])}</View> : null;
}
