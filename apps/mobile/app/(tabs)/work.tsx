import { router } from "expo-router";
import { View } from "react-native";
import { initials, words, type Row } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { Badge, Btn, Card, H2, P, Screen, SignInFirst, Tap, Tile, web } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
import { InviteBar } from "@/lib/invites";
export default function Work() {
  const { s } = useTheme();
  const { me, signedIn, meta } = useApp();
  if (signedIn === false) return <Screen title="My work"><SignInFirst why="Save opportunities, follow your plan and work with your team." /></Screen>;
  return <Screen title="My work"><InviteBar /><View>{meta.features.feed && <Tap onPress={() => router.push("/feed")} icon="newspaper-outline" look="navy"><P bold>News feed</P></Tap>}<Tap onPress={() => router.push("/account/saved")} icon="bookmark-outline" look="gold"><P bold>Saved opportunities and alerts</P></Tap>{meta.features.impact && <Tap onPress={() => router.push("/journey")} icon="footsteps-outline" look="green"><P bold>My business plan in ten steps</P></Tap>}{meta.features.assistant && <Tap onPress={() => router.push("/assistant")} icon="bulb-outline" look="blue"><P bold>Ask the research assistant</P></Tap>}{meta.features.events && <Tap onPress={() => router.push("/events")} icon="calendar-outline" look="clay"><P bold>Events</P></Tap>}</View>
    <H2>My merchant accounts</H2>{me?.organisations.length ? <View>{me.organisations.map((o: Row) => <Card key={o.id} style={{ marginTop: 10 }} tile={<Tile text={initials(o.name)} look="gold" />} onPress={() => router.push(`/orgs/${o.id}`)}><P bold>{o.name}</P><P soft>{o.roles.map(words).join(", ")}</P><View style={s.row}>{o.verification_level > 0 && <Badge tone="gold">{`Verified, level ${o.verification_level}`}</Badge>}{o.institution_status === "pending" && <Badge tone="warn">Institution not confirmed</Badge>}</View></Card>)}</View> : <P soft>Everyone who posts has a merchant account, a business or just you. It is free.</P>}{!!me?.organisations.length && <Btn kind="main" onPress={() => void web("/portal/post")}>Post something on the website</Btn>}<Btn onPress={() => void web("/orgs/new")}>Open a merchant account</Btn></Screen>;
}
