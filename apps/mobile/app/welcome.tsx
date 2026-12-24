import { router } from "expo-router";
import { useApp } from "@/lib/app";
import { Form, H1, Screen } from "@/lib/ui";
export default function Welcome() {
  const { api, reloadMe, meta } = useApp();
  return <Screen title="Finish joining"><H1>Finish joining</H1><Form submit="Finish joining" fields={[{ name: "display_name", label: "Your name", required: true }, { name: "country", label: "Country", kind: "country", joining: true, required: true, help: "Where you live." }, { name: "adult", label: "I am 18 or older", kind: "check" }, { name: "accept_terms", label: "I accept the terms of use and have read the privacy notice", kind: "check" }]} send={async (v) => { await api("/me/complete", { method: "POST", body: v }); await reloadMe(); if (meta.features.feed) router.replace("/account/feed?first=1"); else router.dismissTo("/"); }} /></Screen>;
}
