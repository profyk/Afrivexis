import Ionicons from "@expo/vector-icons/Ionicons";
import { Tabs } from "expo-router";
import type { ColorValue } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useApp } from "@/lib/app";
import {  } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
const icon = (name: keyof typeof Ionicons.glyphMap) => function Icon({ color, size }: { color: ColorValue; size: number }) { return <Ionicons name={name} color={color as string} size={size} />; };
export default function Layout() {
  const { C } = useTheme();
  const { t, me, meta } = useApp(), e = useSafeAreaInsets();
  return <Tabs screenOptions={{ tabBarActiveTintColor: C.tick, tabBarInactiveTintColor: C.soft, headerTintColor: C.head, headerStyle: { backgroundColor: C.surface }, sceneStyle: { backgroundColor: C.page }, tabBarLabelStyle: { fontSize: 12 }, tabBarStyle: { height: 58 + e.bottom, backgroundColor: C.surface, borderTopColor: C.line } }}>
    <Tabs.Screen name="index" options={{ title: t("nav.home"), headerTitle: "Afrivexis", headerStyle: { backgroundColor: C.navy }, headerTintColor: C.white, headerShadowVisible: false, tabBarIcon: icon("home") }} /><Tabs.Screen name="learn" options={{ title: t("nav.learn"), tabBarIcon: icon("book") }} /><Tabs.Screen name="work" options={{ title: "My work", tabBarIcon: icon("briefcase") }} />
    <Tabs.Screen name="messages" options={{ title: t("nav.messages"), tabBarIcon: icon("chatbubbles"), href: meta.features.messaging === false ? null : undefined }} /><Tabs.Screen name="account" options={{ title: t("nav.account"), tabBarIcon: icon("person"), tabBarBadge: me?.unread || undefined }} /></Tabs>;
}
