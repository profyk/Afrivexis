import { useLocalSearchParams } from "expo-router";
import { View } from "react-native";
import { day, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { Act, Badge, Btn, Facts, From, H1, Gallery, H2, Note, open, P, Report, Screen, share, web } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Company() {
  const { s } = useTheme();
  const { slug } = useLocalSearchParams<{ slug: string }>(), { api, me, t } = useApp(), l = useLoad(`/companies/${slug}`);
  return <Screen title={t("nav.companies")} from={l}><From from={l}>{(c) => <><View style={{ gap: 8 }}><H1>{c.name}</H1>{c.tagline && <P>{c.tagline}</P>}<View style={s.row}>{c.verification_level > 0 ? <Badge tone="gold">{`Verified, level ${c.verification_level}: ${c.level.name}`}</Badge> : <Badge>Not verified</Badge>}{c.international && <Badge tone="info">International seller</Badge>}</View></View>
    {c.international && <Note tone="info" title="This seller is outside Africa">Shipping, customs duty and VAT usually come on top of the price. Read what to check on the product page before you order.</Note>}
    {c.caution && <Note tone="bad" title="Warning from Afrivexis">{c.caution.note}</Note>}{c.verification_level > 0 && <P soft>{`${c.level.means} Checked ${day(c.verified_on)}.`}</P>}<P>{c.description}</P><Gallery media={c.media} page={`/companies/${c.slug}`} />
    <Facts items={[["Sectors", c.sectors.map((x: Row) => x.name).join(", ")], ["Place", [c.city, c.country_code].filter(Boolean).join(", ")], ["Can supply", c.capacity], ["Smallest order", c.minimum_order], ["Email", c.public_email], ["Phone", c.public_phone]]} />
    {!!c.offerings.length && <><H2>Products and services</H2>{c.offerings.map((x: Row) => <View key={x.id} style={s.item}><P bold>{x.name}</P>{x.description && <P soft>{x.description}</P>}{x.kind === "product" && <Btn small onPress={() => void web(`/products/${x.id}`)}>See this product</Btn>}</View>)}</>}{!!c.stories?.length && <><H2>Tutorials and news</H2>{c.stories.map((x: Row) => <Btn key={x.slug} onPress={() => void web(`/news/${x.slug}`)}>{x.promotes ? `${x.title} (advertisement)` : x.title}</Btn>)}</>}{!!c.references.length && <><H2>Past work</H2>{c.references.map((x: Row) => <View key={x.id} style={s.item}><P bold>{x.project}</P>{x.description && <P soft>{x.description}</P>}</View>)}</>}
    {c.website && <Btn onPress={() => void open(c.website)}>Visit their website</Btn>}{me && <Act done={c.following ? "Removed." : "You follow this company."} run={async () => { await api(`/companies/${c.id}/follow`, { method: c.following ? "DELETE" : "PUT" }); l.reload(); }}>{c.following ? "Stop following" : "Follow"}</Act>}<Btn onPress={() => void web(`/companies/${c.slug}`)}>Ask to connect on the website</Btn>
    <P soft>{c.disclaimer}</P><View style={s.row}><Btn small onPress={() => void share(c.name, `/companies/${c.slug}`)}>{t("act.share")}</Btn><Report type="company" id={c.id} /></View></>}</From></Screen>;
}
