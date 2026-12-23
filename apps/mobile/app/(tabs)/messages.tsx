import { router } from "expo-router";
import { View } from "react-native";
import { moment, type Row } from "@afrivexis/shared";
import { useApp } from "@/lib/app";
import { others } from "@/lib/people";
import { Badge, P, Pages, Screen, SignInFirst, Tap } from "@/lib/ui";
import { useTheme } from "@/lib/theme";
export default function Messages() {
  const { s } = useTheme();
  const { me, signedIn } = useApp();
  if (signedIn === false) return <Screen title="Messages"><SignInFirst why="Sign in to read your messages." /></Screen>;
  if (!me) return null;
  return <Pages path="/conversations" empty="No messages yet. You can write to people and companies after you connect." row={(c: Row) => <Tap onPress={() => router.push(`/messages/${c.id}`)}><View style={s.row}><P bold>{others(c, me)}</P>{!!c.unread && <Badge tone="info">{`${c.unread} new`}</Badge>}</View><P soft lines={1}>{c.last_mine ? "You: " : ""}{c.last_message}</P><P soft>{moment(c.last_message_at)}</P></Tap>} />;
}
