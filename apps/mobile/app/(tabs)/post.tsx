import { View } from "react-native";
import { categoriesOf, postable, type Row } from "@afrivexis/shared";
import { Need } from "@/home/need";
import { Go } from "@/home/parts";
import { useApp } from "@/lib/app";
import { Card, go, H1, H2, P, Screen, Tile } from "@/lib/ui";

function Choose({ org }: { org: Row }) {
  const { meta } = useApp(), { fits, rest } = postable(org, meta.features), kinds = categoriesOf(org).map((c) => c.label.toLowerCase());
  return <Screen title="Post"><View style={{ gap: 4 }}><H1>What do you want to post?</H1><P soft>{`As ${org.name}`}</P></View>
    {!!fits.length && <View style={{ gap: 10 }}><H2>{kinds.length ? `Best for you: ${kinds.join(", ")}` : "Best for you"}</H2>{fits.map((k) => <Card key={k.key} style={{ alignItems: "center" }} tile={<Tile icon={k.icon} look={k.look} />} onPress={() => go(k.to(org))}><P bold>{k.title}</P><P soft>{k.text}</P></Card>)}</View>}
    {!!rest.length && <View style={{ gap: 4 }}><H2>{fits.length ? "Everything else" : "Choose one"}</H2><View>{rest.map((k) => <Go key={k.key} icon={k.icon} look={k.look} title={k.title} line={k.text} onPress={() => go(k.to(org))} />)}</View></View>}
    {!fits.length && !rest.length && <P soft>Your role in this account cannot post. Ask an owner of the account to change it.</P>}</Screen>;
}
export default function Post() { return <Need kind="merchant" title="Post" why="Sign in to post for your merchant account.">{(org) => <Choose key={org.id} org={org} />}</Need>; }
