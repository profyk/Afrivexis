import { router } from "expo-router";
import { View } from "react-native";
import { BUSINESS_STAGE, checkInDate, day, initials, money, plural, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { InviteBar } from "@/lib/invites";
import { PushBar } from "@/lib/push-ui";
import { Act, Badge, Btn, Card, FormBtn, From, go, H2, Note, P, Screen, Status, Tile, web } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
import { Banner, Fit, Go, Numbers, OnNavy, Soon } from "./parts";

/** The investor page of one account, with the people who wrote and the businesses that fit. */
export function useInvestor(org: Row) {
  const { meta } = useApp(), pages = useLoad("/investment/pages", true), page = (pages.data?.pages as Row[] | undefined)?.find((p) => p.organisation_id === org.id), checked = checkInDate(page), open = !!meta.features.investment;
  const contacts = useLoad<Row[]>(page ? `/investment/pages/${page.id}/contacts` : null, true), cases = useLoad(page && checked && open ? `/investment/cases?page_id=${page.id}&my_criteria=true` : null, true);
  return { pages, page, checked, open, contacts, cases, asking: contacts.data?.filter((c) => c.status === "pending" && c.started_by === "business") ?? [] };
}
export const amount = (c: Row) => c.amount_min ? [c.amount_min, c.amount_max].filter(Boolean).map((v) => money(v, c.currency)).join(" to ") : "Amount shown after you both agree to talk";
export function CaseCard({ c }: { c: Row }) {
  const { s } = useTheme();
  return <Card onPress={() => router.push(`/investment/${c.id}`)}><View style={s.row}><Badge tone="good">Key facts checked</Badge>{c.contact && <Status value={c.contact.status} />}</View><P bold style={{ fontSize: 18, lineHeight: 25 }}>{c.title}</P><P soft>{[c.company, BUSINESS_STAGE[c.stage as keyof typeof BUSINESS_STAGE]].filter(Boolean).join(", ")}</P><P bold>{amount(c)}</P><Fit fit={c.fit} /></Card>;
}
/** One business that wrote, or was written to, with what can be done now. */
export function Contact({ c, reload }: { c: Row; reload: () => void }) {
  const { s } = useTheme(), { api } = useApp();
  const send = async (body: Row) => { const r = await api<Row>(`/investment/contacts/${c.id}`, { method: "POST", body }); reload(); if (body.answer === "accepted" && r.conversation_id) router.push(`/messages/${r.conversation_id}`); };
  return <View style={[s.card, { flexDirection: "column" }]}><View style={{ flexDirection: "row", gap: 12, alignItems: "center" }}><Tile text={initials(c.company)} look="green" /><View style={{ flex: 1 }}><P bold>{c.company}</P><P soft>{`${c.started_by === "business" ? "They wrote" : "You wrote"} on ${day(c.created_at)}`}</P></View><Status value={c.status} /></View><P bold>{c.title}</P><P>{c.message}</P>
    {c.status === "pending" && c.started_by === "business" && <View style={s.row}><Act kind="main" small run={() => send({ answer: "accepted" })} done="You can now write to each other.">Accept and talk</Act><Act small run={() => send({ answer: "declined" })} done="We told them." confirm={{ title: `Decline ${c.company}?`, text: "They see that you declined. You can answer only once.", yes: "Decline" }}>Decline</Act></View>}
    {c.status === "accepted" && <View style={s.row}>{c.conversation_id && <Btn small kind="main" onPress={() => router.push(`/messages/${c.conversation_id}`)}>Messages</Btn>}<FormBtn small label={c.outcome ? "Change the outcome" : "What came of it?"} fields={[{ name: "outcome", label: "Outcome", kind: "select", required: true, options: [{ value: "in_discussion", label: "Still talking" }, { value: "agreement_reported", label: "We made an agreement" }, { value: "no_result", label: "Nothing came of it" }] }]} start={{ outcome: c.outcome }} done="Saved." send={(v) => send(v)} /></View>}</View>;
}
export const Closed = () => <Note title="Introductions are not open yet">They start after a lawyer confirms the rules. Until then your page can be checked and published, so people know what you look for.</Note>;
export const NoPage = () => <View style={{ gap: 12 }}><P>Write what you look for. Our team checks the key facts, and businesses can then find you.</P><Btn kind="gold" onPress={() => void web("/portal/investors")}>Write my investor page</Btn></View>;

export function InvestorHome({ org }: { org: Row }) {
  const v = useInvestor(org), { page, asking } = v, count = (f: (c: Row) => boolean) => v.contacts.data?.filter(f).length, fits: Row[] = v.cases.data?.items ?? [];
  const again = { busy: v.pages.busy, reload: () => [v.pages, v.contacts, v.cases].forEach((x) => x.reload()) };
  return <Screen title="Today" from={again} top={<Banner art={require("../assets/patch.png")} title={!v.pages.data ? org.name : asking.length ? `${plural(asking.length, "business", "businesses")} ${asking.length === 1 ? "wants" : "want"} to talk` : page ? "Nobody is waiting for you" : "Welcome, investor"} text={!page ? "Say what you look for" : v.checked ? `Your facts are checked until ${day(page.check_expires_on)}` : "Your page needs a check"} />}><OnNavy /><InviteBar />
    <From from={v.pages} wait={<Soon />}>{() => !page ? <NoPage /> : <>
      {!!asking.length && <View style={{ gap: 14 }}><View>{asking.slice(0, 4).map((c) => <Go key={c.id} text={initials(c.company)} look="green" title={c.company} line={c.title} onPress={() => router.navigate("/contacts")} />)}</View><Btn kind="gold" onPress={() => router.navigate("/contacts")}>Read and answer</Btn></View>}
      {!v.checked && <View style={{ gap: 12 }}><Note tone="warn" title="Ask for the free check">Businesses can find you, and you can see them, once our team has checked your key facts.</Note><Btn kind={asking.length ? "main" : "gold"} onPress={() => router.navigate("/investor")}>See what is needed</Btn></View>}
      {!v.open ? <Closed /> : v.checked && <View style={{ gap: 10 }}><H2>Businesses that fit</H2><From from={v.cases} wait={<Soon />}>{() => fits.length ? <>{fits.slice(0, 2).map((c) => <CaseCard key={c.id} c={c} />)}{fits.length > 2 && <Btn onPress={() => router.navigate("/businesses")}>{`See all ${fits.length}`}</Btn>}</> : <P soft>None fit your page now. We show them here when they do.</P>}</From></View>}
      <View style={{ gap: 10 }}><H2>Your contacts</H2><Numbers list={[[v.contacts.data && asking.length, "to answer"], [count((c) => c.status === "accepted" && (!c.outcome || c.outcome === "in_discussion")), "still talking"], [count((c) => c.outcome === "agreement_reported"), "agreements reported"]]} /></View></>}</From><PushBar />
    <Note tone="warn" title="Afrivexis does not give investment advice">We check facts, not whether an investment is good. Never pay a fee to invest or to receive money.</Note>{page?.published && <Btn onPress={() => go(`/investment/${page.slug}`)}>See my public page</Btn>}</Screen>;
}
