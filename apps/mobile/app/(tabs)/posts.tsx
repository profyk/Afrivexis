import { router, useLocalSearchParams } from "expo-router";
import { ScrollView, View } from "react-native";
import { CATEGORY, categoryLook, day, plural, POST_FILTERS, POSTED, type Row } from "@afrivexis/shared";
import { Need } from "@/home/need";
import { Go, Soon } from "@/home/parts";
import { useLoad } from "@/lib/app";
import { Badge, Btn, Chip, From, go, P, Screen, Status } from "@/lib/ui";

const looks = (p: Row) => p.kind === "opportunity" ? categoryLook(p.detail) : POSTED[p.kind];
function List({ org }: { org: Row }) {
  const l = useLoad(`/organisations/${org.id}/posts`, true), { show } = useLocalSearchParams<{ show?: string }>(), pick = POST_FILTERS.find(([k]) => k === show) ?? POST_FILTERS[0];
  return <Screen title="Posts" from={l}><Btn kind="gold" onPress={() => router.navigate("/post")}>Post something</Btn><From from={l} wait={<Soon rows={5} />}>{(d) => !d.items.length ? <P soft>Nothing posted yet. Your products, jobs and offers show here, with who answered.</P> : <>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginHorizontal: -16 }} contentContainerStyle={{ gap: 8, paddingHorizontal: 16 }}>{POST_FILTERS.map(([k, label, f]) => { const n = d.items.filter(f).length; return (k === "all" || !!n || k === pick[0]) && <Chip key={k} on={k === pick[0]} onPress={() => router.setParams({ show: k })}>{`${label}, ${n}`}</Chip>; })}</ScrollView>
    <View>{d.items.filter(pick[2]).map((p: Row) => { const k = POSTED[p.kind], x = looks(p); return <Go key={p.kind + p.id} icon={x.icon} look={x.look} title={p.title} line={[p.kind === "opportunity" ? CATEGORY[p.detail] : k.label, `added ${day(p.created_at)}`].join(", ")} badges={<><Status value={p.status} />{!!p.waiting && <Badge tone="warn">{`${p.waiting} waiting for you`}</Badge>}{!!p.answers && k.answer && <Badge>{plural(p.answers, ...k.answer)}</Badge>}</>} onPress={() => go(p.link)} />; })}</View>
    {!d.items.some(pick[2]) && <P soft>None now.</P>}</>}</From></Screen>;
}
export default function Posts() { return <Need kind="merchant" title="Posts" why="Sign in to see what you posted and who answered.">{(org) => <List key={org.id} org={org} />}</Need>; }
