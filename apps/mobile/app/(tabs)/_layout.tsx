import Ionicons from "@expo/vector-icons/Ionicons";
import { Tabs } from "expo-router";
import { View, type ColorValue } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import type { AccountKind } from "@afrivexis/shared";
import { TopBar, useAccount } from "@/lib/account";
import { useApp } from "@/lib/app";
import { useTheme } from "@/lib/theme";

type Name = keyof typeof Ionicons.glyphMap;
/** The screens along the bottom for each kind of account. A screen that is left out stays reachable by a link. */
const BAR: Record<AccountKind, string[]> = { personal: ["index", "learn", "work", "messages", "account"], merchant: ["index", "posts", "post", "messages", "account"], investor: ["index", "businesses", "contacts", "investor", "account"] };
const ICON: Record<string, Name> = { learn: "book-outline", work: "briefcase-outline", messages: "chatbubbles-outline", account: "person-outline", posts: "pricetags-outline", post: "add", businesses: "trending-up-outline", contacts: "people-outline", investor: "reader-outline" };
export default function Layout() {
  const { C } = useTheme(), { t, me, meta } = useApp(), { account } = useAccount(), e = useSafeAreaInsets(), kind = account?.kind ?? "personal", bar = BAR[kind];
  const title: Record<string, string> = { index: kind === "personal" ? t("nav.home") : "Today", learn: t("nav.learn"), work: "My work", messages: t("nav.messages"), account: t("nav.account"), posts: "Posts", post: "Post", businesses: "Businesses", contacts: "Contacts", investor: "My page" };
  const icon = (name: string) => function Icon({ color, focused }: { color: ColorValue; focused: boolean }) {
    const add = name === "post";
    return <View style={{ width: 52, height: 30, borderRadius: 15, alignItems: "center", justifyContent: "center", backgroundColor: add ? C.main : focused ? C.sky : "transparent" }}><Ionicons name={name === "index" ? kind === "personal" ? "home-outline" : "grid-outline" : ICON[name]} color={add ? C.white : color as string} size={23} /></View>;
  };
  const order = [...bar, ...Object.keys(title).filter((x) => !bar.includes(x))];
  return <Tabs screenOptions={{ tabBarActiveTintColor: C.tick, tabBarInactiveTintColor: C.soft, headerTintColor: C.head, headerStyle: { backgroundColor: C.surface }, sceneStyle: { backgroundColor: C.page }, tabBarLabelStyle: { fontSize: 12 }, tabBarIconStyle: { width: 52, height: 30 }, tabBarStyle: { height: 64 + e.bottom, paddingTop: 4, backgroundColor: C.surface, borderTopColor: C.line } }}>
    {order.map((name) => <Tabs.Screen key={name} name={name} options={{ title: title[name], tabBarIcon: icon(name), href: !bar.includes(name) || (name === "messages" && meta.features.messaging === false) ? null : undefined, ...(name === "index" && { header: () => <TopBar /> }), ...(name === "account" && { tabBarBadge: me?.unread || undefined }) }} />)}</Tabs>;
}
