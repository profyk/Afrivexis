import { View } from "react-native";
import { BUSINESS_STAGE, countryNames, day, initials, INSTRUMENT, money, words, type Row } from "@afrivexis/shared";
import { NoPage, useInvestor } from "@/home/investor";
import { Need } from "@/home/need";
import { Soon } from "@/home/parts";
import { useApp } from "@/lib/app";
import { Act, Badge, Btn, Facts, FormBtn, From, H2, Note, P, Screen, Status, Tile, web } from "@/lib/ui";
import { useTheme } from "@/lib/theme";

function Page({ org }: { org: Row }) {
  const { s } = useTheme(), { api, meta } = useApp(), v = useInvestor(org), p = v.page, c = p?.check, going = c && !["passed", "not_passed"].includes(c.status), again = v.pages.reload;
  const sectors = meta.sectors.filter((x: Row) => p?.sector_ids?.includes(x.id)).map((x: Row) => x.name).join(", ");
  return <Screen title="My page" from={v.pages}><From from={v.pages} wait={<Soon />}>{(d) => !p ? <NoPage /> : <>
    <View style={[s.card, { alignItems: "center" }]}><Tile text={initials(p.name)} look="green" size={56} /><View style={{ flex: 1, gap: 6 }}><P bold>{p.name}</P><View style={s.row}><Badge tone={p.published ? "good" : "plain"}>{p.published ? "Published" : "Not published"}</Badge>{v.checked ? <Badge tone="good">Key facts checked</Badge> : <Badge tone="warn">Not checked yet</Badge>}</View></View></View>
    <View style={{ gap: 10 }}><H2>The check</H2><P>{v.checked ? `Your facts are checked. This is good until ${day(p.check_expires_on)}.` : "Your page goes live after our team checks the key facts. The check is free."}</P>{p.new_facts && <Note tone="warn">Your changed facts wait for a check. The old ones show until then.</Note>}{going && <Status value={c.status} />}{c?.message && <Note title="From our analyst">{c.message}</Note>}
      {going && c.items.map((i: Row) => <View key={i.id} style={s.item}><P bold>{i.title}</P>{i.owner_answer && <P soft>{i.owner_answer}</P>}{i.result && <Badge tone={i.result === "confirmed" ? "good" : "warn"}>{words(i.result)}</Badge>}<FormBtn small label={i.owner_answer ? "Change my answer" : "Answer"} title={i.title} fields={[{ name: "answer", label: "Where can we confirm this?", kind: "long", required: true, help: "Name the register, document or person." }]} start={{ answer: i.owner_answer }} done="Saved." send={async (x) => { await api(`/investment/checks/${c.id}/items/${i.id}`, { method: "PUT", body: x }); again(); }} /></View>)}
      {!going && <Act kind={v.checked ? "line" : "gold"} done="We will start the check." run={async () => { await api(`/investment/pages/${p.id}/check`, { method: "POST" }); again(); }}>{c ? "Ask for a new check" : "Ask for the free check"}</Act>}
      <Act run={async () => { await api(`/investment/pages/${p.id}/publish`, { method: "POST", body: { published: !p.published } }); again(); }} done={p.published ? "Your page is hidden." : "Saved."}>{p.published ? "Hide my page" : "Publish my page"}</Act></View>
    <View style={{ gap: 4 }}><H2>What you look for</H2><Facts items={[["Sectors", sectors || "Any"], ["Countries", p.country_codes?.length ? countryNames(p.country_codes) : "Any"], ["Stages", p.stages?.map((x: keyof typeof BUSINESS_STAGE) => BUSINESS_STAGE[x]).join(", ") || "Any"], ["What you offer", p.instruments?.map((x: string) => (INSTRUMENT as Record<string, string>)[x] ?? words(x)).join(", ")], ["Amount", [p.amount_min, p.amount_max].filter(Boolean).map((x) => money(x, p.currency)).join(" to ")]]} /></View>
    <Btn onPress={() => void web("/portal/investors")}>Edit my page</Btn><Note tone="warn" title="Know the risks">{typeof d.risks === "string" ? d.risks : d.risks?.join(" ")}</Note></>}</From></Screen>;
}
export default function MyPage() { return <Need kind="investor" title="My page" why="Sign in to see your investor page.">{(org) => <Page key={org.id} org={org} />}</Need>; }
