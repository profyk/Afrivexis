import { View } from "react-native";
import type { Row } from "@afrivexis/shared";
import { useApp } from "./app";
import { Act, Note } from "./ui";
import { useTheme } from "./theme";
/** Things that wait for this person's answer, shown first. */
export function InviteBar() {
  const { s } = useTheme();
  const { api, me, reloadMe } = useApp();
  if (!me) return null;
  return <>{me.legal_to_accept.map((d: Row) => <Note key={d.slug} tone="warn" title={`Please read our new ${d.title ?? d.slug}`}><View style={s.row}><Act small kind="main" run={async () => { await api("/me/accept", { method: "POST", body: { document: d.slug, version: d.version } }); await reloadMe(); }}>I accept</Act></View></Note>)}
    {me.invitations.map((i: Row) => <Note key={i.id} title={`${i.organisation ?? "An organisation"} invited you to its team`}><View style={s.row}>{([[true, "Join"], [false, "No, thank you"]] as const).map(([accept, l]) => <Act key={l} small kind={accept ? "main" : "line"} run={async () => { await api("/invitations/answer", { method: "POST", body: { accept, id: i.id } }); await reloadMe(); }}>{l}</Act>)}</View></Note>)}</>;
}
