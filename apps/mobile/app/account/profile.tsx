import { profileForm } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { Form, Screen, SignInFirst } from "@/lib/ui";
export default function Profile() {
  const { api, me, reloadMe } = useApp();
  return <Screen title="My profile">{me ? <Form fields={profileForm.filter((f) => f.kind !== "list")} start={{ ...me.profile, display_name: me.display_name, sectors: me.sectors }} done="Saved." send={async (v) => { await api("/me", { method: "PATCH", body: v }); await reloadMe(); }} /> : <SignInFirst why="Sign in to see your profile." />}</Screen>;
}
