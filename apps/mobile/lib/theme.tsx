import AsyncStorage from "@react-native-async-storage/async-storage";
import { setBackgroundColorAsync } from "expo-system-ui";
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Appearance, Platform, StyleSheet, useColorScheme } from "react-native";
import { LOOK, LOOK_DARK, type Tone } from "@afrivexis/shared";

/** Colours are named by their job, the same names as on the website. Navy areas stay navy in both modes, so white text on them is always right. */
const LIGHT = { page: "#ffffff", surface: "#ffffff", ink: "#0a1a3f", head: "#06225a", navy: "#06225a", main: "#06225a", tick: "#06225a", blue: "#0b4fb3", sky: "#e9f0fb", mist: "#f4f7fc", line: "#d3dcec", edge: "#8494b3", soft: "#4d5b78", hint: "#6b7896", gold: "#e0a11b", onGold: "#0a1a3f", bad: "#a81f2d", alert: "#a81f2d", white: "#ffffff" };
type Colours = typeof LIGHT;
const DARK: Colours = { page: "#0a1428", surface: "#121f3b", ink: "#e9eefa", head: "#cfdcfb", navy: "#0e2a66", main: "#1f57c3", tick: "#8fbaff", blue: "#8fbaff", sky: "#1c2f5a", mist: "#0f1a33", line: "#2c3e66", edge: "#7387b3", soft: "#aab7d4", hint: "#94a3c4", gold: "#e0a11b", onGold: "#0a1a3f", bad: "#ff9fa8", alert: "#a81f2d", white: "#ffffff" };
type Tones = Record<Tone, [ink: string, paper: string]>;
const TONES: Tones = { good: ["#0f6b46", "#e3f4ec"], warn: ["#7a4b00", "#fdf1d6"], bad: ["#a81f2d", "#fdeaec"], info: ["#0b4fb3", "#e9f0fb"], plain: ["#4d5b78", "#f4f7fc"], gold: ["#7a4b00", "#fdf3dc"] };
const TONES_DARK: Tones = { good: ["#7fdcb0", "#113627"], warn: ["#f5c969", "#3a2d0d"], bad: ["#ff9fa8", "#451b23"], info: ["#8fbaff", "#1c2f5a"], plain: ["#aab7d4", "#1a2947"], gold: ["#f0bf55", "#372b10"] };
const styles = (C: Colours) => StyleSheet.create({
  body: { fontSize: 16, lineHeight: 24, color: C.ink }, soft: { fontSize: 15, lineHeight: 22, color: C.soft }, bold: { fontSize: 16, lineHeight: 23, fontWeight: "600", color: C.ink }, h1: { fontSize: 26, lineHeight: 32, fontWeight: "700", color: C.ink }, h2: { fontSize: 20, lineHeight: 26, fontWeight: "700", color: C.ink }, link: { fontSize: 16, lineHeight: 24, color: C.blue, textDecorationLine: "underline" },
  card: { flexDirection: "row", gap: 12, borderWidth: 1, borderColor: C.line, borderRadius: 14, padding: 14, backgroundColor: C.surface },
  row: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: 8 }, item: { paddingVertical: 14, borderBottomWidth: 1, borderBottomColor: C.line, gap: 4 }, input: { minHeight: 48, borderWidth: 1, borderColor: C.edge, borderRadius: 8, paddingHorizontal: 12, paddingVertical: 10, fontSize: 16, color: C.ink, backgroundColor: C.surface }, page: { padding: 16, gap: 16 },
});
const LOOKS = { light: { dark: false, C: LIGHT, s: styles(LIGHT), TONE: TONES, TILE: LOOK }, dark: { dark: true, C: DARK, s: styles(DARK), TONE: TONES_DARK, TILE: LOOK_DARK } };
export type Choice = "auto" | "light" | "dark";
const Context = createContext({ ...LOOKS.light, choice: "auto" as Choice, choose: (_: Choice) => {} });
export const useTheme = () => useContext(Context);

/** "auto" follows the phone. A choice stays on this phone, and also changes the keyboard and the phone's own dialogs. */
export function ThemeProvider({ children }: { children: ReactNode }) {
  const device = useColorScheme(), [choice, set] = useState<Choice | null>(null);
  useEffect(() => { AsyncStorage.getItem("theme").catch(() => null).then((x) => set(x === "light" || x === "dark" ? x : "auto")); }, []);
  useEffect(() => { if (choice && Platform.OS !== "web") Appearance.setColorScheme(choice === "auto" ? "unspecified" : choice); }, [choice]);
  const look = LOOKS[(choice && choice !== "auto" ? choice : device) === "dark" ? "dark" : "light"];
  useEffect(() => { if (Platform.OS !== "web") void setBackgroundColorAsync(look.C.page); }, [look]);
  const value = useMemo(() => ({ ...look, choice: choice ?? "auto", choose: (x: Choice) => { set(x); void AsyncStorage.setItem("theme", x); } }), [look, choice]);
  return choice && <Context.Provider value={value}>{children}</Context.Provider>;
}
