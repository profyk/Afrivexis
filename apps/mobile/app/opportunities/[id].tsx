import { useLocalSearchParams } from "expo-router";
import { View } from "react-native";
import { CATEGORY, day, moment, money, words, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Act, Badge, Btn, Closing, Facts, From, Gallery, H1, H2, Note, open, P, Report, Screen, share, SignInFirst, Status, web } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function One() {
  const { s } = useTheme();
  const { id } = useLocalSearchParams<{ id: string }>(), { api, me, signedIn, meta, t } = useApp(), l = useLoad(`/opportunities/${id}`, true), saved = useLoad<Row[]>(me ? "/opportunities/saved" : null);
  const mine = saved.data?.some((x) => x.id === id), org = me?.organisations.find((o: Row) => o.permissions.includes("docs.read"));
  return <Screen title={t("nav.opportunities")} from={l}><From from={l}>{(o) => <><View style={{ gap: 8 }}><H1>{o.title}</H1><P soft>{o.buyer_name}</P><View style={s.row}><Closing at={o.closes_at} /><Status value={o.official ? "official" : o.status} />{o.details?.pay && <Badge>{words(o.details.pay)}</Badge>}</View></View>
    {o.caution && <Note tone="bad" title="Warning from Afrivexis">{o.caution}</Note>}{!!o.warnings.length && <Note tone="warn" title="Watch out for these signs">{<>{o.warnings.map((w: Row) => <P key={w.code}>{w.advice}</P>)}</>}</Note>}
    {o.own_offer ? <Note>{`${o.buyer_name} posted this offer directly, so there is no notice elsewhere. Never pay to apply.`}</Note> : <><Note>{t("opp.check_first")}</Note><Btn kind="gold" onPress={() => void open(o.source_url)}>{t("opp.source")}</Btn></>}{o.accepts_applications && o.status !== "closed" && <Btn onPress={() => void web(`/opportunities/${o.id}`)}>Answer on the website</Btn>}
    {me ? <Act run={async () => { await api(`/opportunities/${id}/save`, mine ? { method: "DELETE" } : { method: "PUT", body: {} }); saved.reload(); }} done={mine ? "Removed." : "Saved. We will remind you before it closes."}>{mine ? `${t("act.saved")}. Press to remove` : t("act.save")}</Act> : signedIn === false && <SignInFirst why="Sign in to save this and get a reminder before it closes." />}
    <P>{o.description}</P><Gallery media={o.media} page={`/opportunities/${o.id}`} /><Facts items={[["Kind", `${CATEGORY[o.category]}, ${words(o.type)}`], [t("opp.closes"), o.closes_at && moment(o.closes_at, o.timezone)], ["Place", o.location ?? meta.countries.find((c: Row) => c.code === o.country_code)?.name], ["Value", o.value_min || o.value_max ? [o.value_min, o.value_max].filter(Boolean).map((v) => money(v, o.currency)).join(" to ") : null], ["Who can apply", o.eligibility], ["How to apply", [o.submission_method, o.submission_instructions].filter(Boolean).join(". ")], ["Contact", o.contact_details], ["Source", `${o.source_name}. Checked ${day(o.last_checked_at ?? o.captured_at)}.`]]} />
    {!!o.requirements.length && <><H2>What you need</H2>{o.requirements.map((r: Row) => <P key={r.description}>{`• ${r.description}${r.mandatory ? " (compulsory)" : ""}`}</P>)}</>}{!!o.documents.length && <><H2>Documents</H2>{o.documents.map((d: Row) => <Btn key={d.url} onPress={() => void open(d.url)}>{d.title}</Btn>)}</>}
    {org && o.category === "procurement" && <><H2>{`For ${org.name}`}</H2><Btn onPress={() => void web(`/orgs/${org.id}/readiness?for=${o.id}`)}>Check if we are ready</Btn></>}
    <View style={s.row}><Btn small onPress={() => void share(o.title, `/opportunities/${o.id}`)}>{t("act.share")}</Btn><Report type="opportunity" id={o.id} /></View></>}</From></Screen>;
}
