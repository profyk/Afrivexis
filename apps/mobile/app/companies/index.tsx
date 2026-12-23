import { router, Stack } from "expo-router";
import { useState } from "react";
import { TextInput, View } from "react-native";
import { COMPANY_TYPE, initials, opts, query, words, type Row } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { Badge, Btn, Card, Choose, P, Pages, Tile } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Companies() {
  const { C, s } = useTheme();
  const { t, meta } = useApp(), [q, setQ] = useState(""), [f, setF] = useState<Row>({});
  return <><Stack.Screen options={{ title: t("nav.companies") }} /><Pages cards path={`/companies${query({ ...f, size: 20 })}`} empty="No company matches yet." head={<><View style={{ flexDirection: "row", gap: 8 }}><TextInput accessibilityLabel="Company, product or service" placeholder="Company, product or service" placeholderTextColor={C.hint} style={[s.input, { flex: 1, minWidth: 0 }]} value={q} onChangeText={setQ} returnKeyType="search" onSubmitEditing={() => setF({ ...f, q })} /><Btn kind="main" onPress={() => setF({ ...f, q })}>{t("act.search")}</Btn></View><Choose label="Sector" value={f.sector_id} options={meta.sectors.map((x: Row) => ({ value: x.id, label: x.name }))} none="Every sector" onChange={(v) => setF({ ...f, sector_id: v })} /><Choose label="Type of company" value={f.company_type} options={opts(COMPANY_TYPE)} none="Every type" onChange={(v) => setF({ ...f, company_type: v })} /></>}
    row={(c) => <Card style={{ flexGrow: 1 }} tile={<Tile text={initials(c.name)} look="gold" />} onPress={() => router.push(`/companies/${c.slug}`)}><P bold>{c.name}</P>{c.tagline && <P>{c.tagline}</P>}<P soft>{[c.city, c.country_code, c.sectors.join(", ")].filter(Boolean).join(", ")}</P><View style={s.row}>{c.verification_level > 0 ? <Badge tone="gold">{`Verified, level ${c.verification_level}`}</Badge> : <Badge>Not verified</Badge>}{c.international && <Badge tone="info">International seller</Badge>}{c.company_types.slice(0, 2).map((x: string) => <Badge key={x}>{words(x)}</Badge>)}</View></Card>} /></>;
}
