import AsyncStorage from "@react-native-async-storage/async-storage";
import Ionicons from "@expo/vector-icons/Ionicons";
import { router } from "expo-router";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { AccessibilityInfo, Pressable, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { accountsOf, initials, peopleWaiting, waitingFor, type Account, type AccountKind, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "./app";
import { useTheme } from "./theme";
import { Badge, Btn, NARROW, P, Sheet, Tile, web, WIDE } from "./ui";

type Ctx = { account: Account | null; accounts: Account[]; use: (a: Account) => void; choosing: boolean; setChoosing: (on: boolean) => void };
const Context = createContext<Ctx>({ account: null, accounts: [], use: () => {}, choosing: false, setChoosing: () => {} });
export const useAccount = () => useContext(Context);

/** Which account someone works for. The choice stays on this phone, and an account they have left falls back to their own. */
export function AccountProvider({ children }: { children: ReactNode }) {
  const { me } = useApp(), [key, setKey] = useState("me"), [choosing, setChoosing] = useState(false);
  const who = me?.id as string | undefined;
  useEffect(() => { if (who) void AsyncStorage.getItem(`account:${who}`).then((k) => setKey(k ?? "me"), () => setKey("me")); }, [who]);
  const accounts = useMemo(() => me ? accountsOf(me) : [], [me]), account = accounts.find((a) => a.key === key) ?? accounts[0] ?? null;
  const use = useCallback((a: Account) => {
    setChoosing(false); setKey(a.key); void AsyncStorage.setItem(`account:${who}`, a.key);
    router.navigate("/"); AccessibilityInfo.announceForAccessibility(`You now use ${a.name}.`);
  }, [who]);
  const value = useMemo(() => ({ account, accounts, use, choosing, setChoosing }), [account, accounts, use, choosing]);
  return <Context.Provider value={value}>{children}<Sheet open={choosing} onClose={() => setChoosing(false)} title="Use Afrivexis as"><AccountList /></Sheet></Context.Provider>;
}

const LOOK = { personal: "blue", merchant: "gold", investor: "green" } as const;
function AccountRow({ a }: { a: Account }) {
  const { C, s } = useTheme(), { meta } = useApp(), { account, use } = useAccount(), on = a.key === account?.key;
  const posts = useLoad<Row>(a.org && !on ? `/organisations/${a.org.id}/posts` : null), prices = useLoad<Row>(a.kind === "merchant" && !on && meta.features.rfqs && a.org!.supplies && a.org!.permissions.includes("quote.read") ? `/organisations/${a.org!.id}/quotations` : null);
  const waiting = peopleWaiting(waitingFor(a.org?.id, (posts.data?.items as Row[] | undefined)?.filter((p) => (p.kind === "investor_page") === (a.kind === "investor")), prices.data?.invitations));
  return <Pressable accessibilityRole="radio" aria-checked={on} onPress={() => use(a)} style={({ pressed }) => [s.card, { alignItems: "center", borderColor: on ? C.tick : C.line, borderWidth: on ? 2 : 1 }, pressed && { backgroundColor: C.mist }]}>
    <Tile text={initials(a.name)} look={LOOK[a.kind]} size={48} /><View style={{ flex: 1, gap: 2 }}><P bold>{a.name}</P><P soft>{a.line}</P>{(!!waiting || a.org?.verification_level > 0) && <View style={s.row}>{!!waiting && <Badge tone="warn">{`${waiting} waiting`}</Badge>}{a.org?.verification_level > 0 && <Badge tone="good">{`Verified, level ${a.org!.verification_level}`}</Badge>}</View>}</View>
    {on ? <Badge tone="info">Using now</Badge> : <Ionicons name="chevron-forward" size={20} color={C.soft} />}</Pressable>;
}
export function AccountList() {
  const { accounts } = useAccount();
  return <View accessibilityRole="radiogroup" style={{ gap: 10 }}>{accounts.map((a) => <AccountRow key={a.key} a={a} />)}<Btn onPress={() => void web("/orgs/new")}>Open a merchant or investor account</Btn></View>;
}

const KIND: Record<AccountKind, string> = { personal: "Personal account", merchant: "Merchant account", investor: "Investor account" };
/** The top of the first screen: which account this is, a way to change it, and what is new. */
export function TopBar() {
  const { C } = useTheme(), { me, signedIn } = useApp(), { account, setChoosing } = useAccount(), e = useSafeAreaInsets();
  return <View style={{ backgroundColor: C.navy, paddingTop: e.top }}><View style={{ flexDirection: "row", alignItems: "center", minHeight: 56, paddingLeft: 16, paddingRight: 8, gap: 8, width: "100%", maxWidth: account?.kind && account.kind !== "personal" ? NARROW : WIDE, alignSelf: "center" }}>
    {account ? <Pressable accessibilityRole="button" accessibilityLabel={`Using Afrivexis as ${account.name}. ${KIND[account.kind]}. Change account`} onPress={() => setChoosing(true)} style={({ pressed }) => ({ flex: 1, flexDirection: "row", alignItems: "center", gap: 10, minHeight: 48, opacity: pressed ? 0.7 : 1 })}><View style={{ flexShrink: 1 }}><Text numberOfLines={1} style={{ color: C.white, fontSize: 17, lineHeight: 22, fontWeight: "700" }}>{account.name}</Text><Text style={{ color: "#dbe4f5", fontSize: 13, lineHeight: 18 }}>{KIND[account.kind]}</Text></View><Ionicons name="chevron-down" size={18} color={C.white} /></Pressable>
      : <Text accessibilityRole="header" style={{ flex: 1, color: C.white, fontSize: 19, fontWeight: "700" }}>Afrivexis</Text>}
    {me ? <Pressable accessibilityRole="button" accessibilityLabel={me.unread ? `Notifications, ${me.unread} new` : "Notifications"} onPress={() => router.push("/account/notifications")} style={({ pressed }) => ({ width: 48, height: 48, alignItems: "center", justifyContent: "center", opacity: pressed ? 0.7 : 1 })}><Ionicons name="notifications-outline" size={24} color={C.white} />{!!me.unread && <View style={{ position: "absolute", top: 5, right: 4, minWidth: 19, height: 19, borderRadius: 10, paddingHorizontal: 5, backgroundColor: C.gold, alignItems: "center", justifyContent: "center" }}><Text style={{ color: C.onGold, fontSize: 12, fontWeight: "700" }}>{me.unread > 99 ? "99+" : me.unread}</Text></View>}</Pressable>
      : signedIn === false && <Pressable accessibilityRole="button" onPress={() => router.push("/sign-in")} style={{ minHeight: 48, paddingHorizontal: 12, justifyContent: "center" }}><Text style={{ color: C.white, fontSize: 16, fontWeight: "600" }}>Sign in</Text></Pressable>}</View></View>;
}
