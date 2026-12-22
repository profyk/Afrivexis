import { useState } from "react";
import { day } from "@afrivexis/shared";
import { signOut, useApp } from "@/lib/app";
import { Act, H1, Note, P, Screen, web, Btn } from "@/lib/ui";
export default function Delete() {
  const { api, me, reloadMe, say } = useApp(), [until, setUntil] = useState<string | null>(null);
  if (!me) return <Screen title="Delete my account"><P>Sign in first. If you can’t sign in, use the form on the website.</P><Btn onPress={() => void web("/delete-account")}>Open the form</Btn></Screen>;
  const when = me.deletion?.after ?? me.deletion?.delete_after ?? until;
  return <Screen title="Delete my account"><H1>Delete my account</H1>{me.deletion ? <><Note tone="warn" title="Your account will be deleted">{when ? `On ${day(when)}.` : "Within 30 days."}</Note><Act kind="main" done="Your account stays." run={async () => { await api("/me/delete/cancel", { method: "POST" }); await reloadMe(); }}>Keep my account</Act></> : <><P>We delete your profile, saved items, plan and messages you wrote. We keep only what the law requires, such as records of security events.</P>
    <Act kind="bad" confirm={{ title: "Delete your account now?", text: "This can’t be undone.", yes: "Delete now" }} run={async () => { await api("/me/delete", { method: "POST", body: { when: "now" } }); await signOut(); say("Your account is deleted."); }}>Delete now</Act><Act run={async () => { const r = await api("/me/delete", { method: "POST", body: { when: "in_30_days" } }); setUntil(r.after ?? r.delete_after ?? null); await reloadMe(); }} done="You can change your mind for 30 days.">Delete in 30 days</Act></>}</Screen>;
}
