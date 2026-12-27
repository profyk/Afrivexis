import { router } from "expo-router";
import { View } from "react-native";
import { peopleWaiting, plural, waitingFor, type PageOf, type Row } from "@afrivexis/shared";
import { useApp, useLoad } from "@/lib/app";
import { InviteBar } from "@/lib/invites";
import { PushBar } from "@/lib/push-ui";
import { Btn, Closing, From, go, H2, P, Screen } from "@/lib/ui";
import { Banner, Go, Numbers, OnNavy, Soon } from "./parts";

/** A merchant's day: who waits for an answer first, then how the account does. Every number comes from the account's own records. */
export function MerchantHome({ org }: { org: Row }) {
  const { meta } = useApp(), f = meta.features, can = (p: string) => org.permissions.includes(p), at = `/organisations/${org.id}`;
  const posts = useLoad(`${at}/posts`, true), quotes = useLoad(can("quote.read") && f.rfqs && org.supplies ? `${at}/quotations` : null, true), fans = useLoad(f.feed && can("org.read") ? `${at}/followers` : null, true);
  const match = useLoad<PageOf>(can("opps.team") && org.supplies ? `/opportunities/matches?org=${org.id}` : null, true), ready = useLoad(can("docs.read") && f.readiness ? `${at}/readiness` : null, true), page = useLoad(f.companies && can("company.edit") ? `${at}/company` : null, true);
  const partners = useLoad<PageOf>(f.business_matching && can("network.request") ? `${at}/matches?side=${org.supplies && !org.buys ? "seller" : "buyer"}` : null, true);
  const list = waitingFor(org.id, (posts.data?.items as Row[] | undefined)?.filter((p) => p.kind !== "investor_page"), quotes.data?.invitations), people = peopleWaiting(list), more = list.length - 5, known = posts.data && (quotes.data || quotes.error || !can("quote.read") || !f.rfqs || !org.supplies);
  const soon = (ready.data?.items as Row[] | undefined)?.filter((i) => ["expiring", "expired", "expires_first"].includes(i.state)).length ?? 0, answers = (posts.data?.items as Row[] | undefined)?.reduce((n, p) => n + (p.answers ?? 0), 0);
  const again = { busy: posts.busy, reload: () => [posts, quotes, fans, match, ready, page, partners].forEach((x) => x.reload()) };
  return <Screen title="Today" from={again} top={<Banner art={require("../assets/quilt.png")} title={!known ? org.name : list.length ? `${plural(people, "person", "people")} ${people === 1 ? "is" : "are"} waiting for you` : "Nobody is waiting for you"} text={!known ? "One moment" : list.length ? "What closes first is at the top" : "A good time to post something new"} />}><OnNavy /><InviteBar />
    <From from={posts} wait={<Soon />}>{(d) => <>{list.length ? <View style={{ gap: 14 }}><View>{list.slice(0, 5).map((w) => <Go key={w.key} icon={w.icon} look={w.look} title={w.title} line={w.text} badges={w.closes_at && <Closing at={w.closes_at} />} onPress={() => go(w.to)} />)}</View><Btn kind="gold" onPress={() => go(list[0].to)}>Answer the first one</Btn>{more > 0 && <Btn onPress={() => router.navigate("/posts?show=waiting")}>{`See ${more} more`}</Btn>}</View> : <Btn kind="gold" onPress={() => router.navigate("/post")}>Post something</Btn>}
      <View style={{ gap: 10 }}><H2>Your account</H2><Numbers list={[[d.live, "live posts"], [answers, "answers so far"], ...(fans.data ? [[fans.data.new_this_week, "new followers this week"] as [number, string]] : [])]} /></View></>}</From><PushBar />
    {(!!match.data?.items.length || ready.data || page.data || partners.data) && <View style={{ gap: 4 }}><H2>Keep going</H2><View>
      {partners.data && <Go icon="git-network-outline" look="green" title={partners.data.items.length ? `${plural(partners.data.total ?? partners.data.items.length, "business fits", "businesses fit")} yours` : "Find businesses that fit"} line={partners.data.items.length ? "See why, and ask to talk" : "Say what you need, and we keep looking"} onPress={() => router.push(partners.data!.items.length ? `/orgs/${org.id}/partners` : `/orgs/${org.id}/needs`)} />}
      {!!match.data?.items.length && <Go icon="sparkles-outline" look="gold" title={`${plural(match.data.total ?? match.data.items.length, "opportunity", "opportunities")} fit your business`} line={`Picked from what ${org.name} does`} onPress={() => go(`/orgs/${org.id}/matches`)} />}
      {ready.data && <Go icon="folder-open-outline" look={soon ? "clay" : "teal"} title={soon ? `${plural(soon, "paper")} need your attention` : "Your tender papers"} line={`${ready.data.ready} of ${ready.data.of} ready`} onPress={() => router.push(`/orgs/${org.id}`)} />}
      {page.data && (page.data.completeness.percent < 100 || !page.data.published) && <Go icon="business-outline" look="blue" title={page.data.published ? "Complete your public page" : "Make your page public"} line={`${page.data.completeness.percent}% complete. Buyers read it before they write.`} onPress={() => go(`/orgs/${org.id}/company`)} />}</View></View>}
    <Btn onPress={() => router.push(`/orgs/${org.id}`)}>All tools for this account</Btn>{posts.old && <P soft>You are offline. These are saved copies.</P>}</Screen>;
}
