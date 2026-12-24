import { router } from "expo-router";
import { View } from "react-native";
import { AREA, sectorIcon, type Row } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { Card, Grid, H2, P, Screen, Tile } from "@/lib/ui";
/** Every industry in its group. A featured part, such as aviation, has a card of its own. */
export default function Industries() {
  const { t, meta } = useApp(), list = (k: string): Row[] => meta.sectors.filter((s: Row) => (s.area ?? "services") === k && (!s.parent_id || s.featured));
  return <Screen wide title={t("nav.sectors")}><P>Choose yours. See its companies, open work, rules and warnings.</P>
    {Object.entries(AREA).filter(([k]) => list(k).length).map(([k, v]) => <View key={k} style={{ gap: 10 }}><H2>{v}</H2><Grid tablet={3} phone={2}>{list(k).map((s) => <Card key={s.id} style={{ flexDirection: "column", flexGrow: 1 }} tile={<Tile icon={sectorIcon(s.code)} look={s.featured ? "gold" : "navy"} />} onPress={() => router.push(`/industries/${s.code}`)}><P bold>{s.name}</P></Card>)}</Grid></View>)}</Screen>;
}
