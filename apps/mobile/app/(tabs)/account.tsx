import { router, type Href } from "expo-router";
import { View } from "react-native";
import { BUILT_IN, type Row } from "@afrivexis/shared";
import { AccountList } from "@/lib/account";
import { signOut, useApp, useLoad } from "@/lib/app";
import { Act, Badge, Btn, Choose, H1, H2, Note, P, Screen, Tap, web } from "@/lib/ui";
import { useTheme, type Choice } from "@/lib/theme";
export default function Account() {
  const { s, choice, choose } = useTheme();
  const { me, meta, signedIn, t, lang, setLang, api } = useApp(), langs = useLoad<Row[]>("/languages");
  const link = (to: string, l: string, badge?: number) => <Tap key={to} onPress={() => router.push(to as Href)}><View style={s.row}><P bold>{l}</P>{!!badge && <Badge tone="info">{badge}</Badge>}</View></Tap>, site = (p: string, l: string) => <Tap key={p} onPress={() => void web(p)}><P>{l}</P></Tap>;
  return <Screen title={t("nav.account")}>{me ? <><H1>{me.display_name}</H1><P soft>{me.email}</P><H2>Use Afrivexis as</H2><AccountList /><H2>You and your settings</H2>{me.deletion && <Note tone="warn" title="Your account will be deleted"><Act small run={() => api("/me/delete/cancel", { method: "POST" })} done="Your account stays.">Keep my account</Act></Note>}<View>{link("/account/notifications", t("nav.notifications"), me.unread)}{link("/account/saved", "Saved and alerts")}{link("/account/profile", "My profile")}{!!meta.features.feed && link("/account/feed", "My news feed")}{link("/account/alerts", "What we may tell you about")}{link("/account/security", "Security")}{link("/account/delete", "Delete my account")}</View></> : signedIn === false && <><H1>Join free</H1><P>Save opportunities, get reminders and follow your plan.</P><Btn kind="main" onPress={() => router.push("/sign-up")}>{t("auth.sign_up")}</Btn><Btn onPress={() => router.push("/sign-in")}>{t("auth.sign_in")}</Btn></>}
    <H2>{t("lang.label")}</H2><Choose label={t("lang.label")} value={lang} options={(langs.data ?? [{ code: "en", name: "English", status: "checked" }]).filter((l) => BUILT_IN[l.code]).map((l) => ({ value: l.code, label: l.name + (l.status === "draft" ? " (draft)" : "") }))} onChange={(c) => { if (c) { setLang(c); if (me) api("/me", { method: "PATCH", body: { ui_language: c } }).catch(() => {}); } }} />{lang !== "en" && <P soft>{t("lang.draft")}</P>}
    <H2>{t("theme.label")}</H2><Choose label={t("theme.label")} value={choice} options={(["auto", "light", "dark"] as const).map((x) => ({ value: x, label: t(`theme.${x}`) }))} onChange={(x) => { if (x) choose(x as Choice); }} />
    <H2>Help and trust</H2><View>{site("/help", t("nav.help"))}{site("/safety", "Stay safe from scams")}{site("/verification", "How we check")}{site("/legal/privacy", "Privacy notice")}{site("/legal/terms", "Terms of use")}{site("/contact", "Contact us")}</View>{me && <Act run={signOut}>{t("auth.sign_out")}</Act>}</Screen>;
}
