import Link from "@/components/link";
import { day, plural, STORY, TOPIC, type Row } from "@afrivexis/shared";
import { Icon } from "./icon";
import { Badge } from "./ui";

/** Says what a post is, and that it sells something when it does. */
export const Labels = ({ s }: { s: Row }) => <><Badge tone={s.promotes ? "gold" : "info"}>{STORY[s.kind as keyof typeof STORY]}</Badge>{s.promotes && <Badge tone="gold">Advertisement</Badge>}</>;
export function StoryCard({ s }: { s: Row }) {
  return <li className="card card-link flex flex-col gap-3 overflow-hidden">{s.picture && <img src={s.picture} alt="" loading="lazy" decoding="async" className="skip-low -mx-[1.1rem] -mt-[1.1rem] aspect-[16/9] w-[calc(100%+2.2rem)] max-w-none bg-mist object-cover" />}
    <div className="flex flex-wrap items-center gap-2"><Labels s={s} />{s.has_video && <span className="flex items-center gap-1 text-[.925rem] text-soft"><Icon name="play-circle-outline" className="size-5" />Video</span>}</div>
    <div><h2 className="text-[1.1rem]"><Link href={`/news/${s.slug}`} className="cover hover:underline">{s.title}</Link></h2><p className="mt-1 line-clamp-3">{s.summary}</p></div>
    <p className="mt-auto text-[.925rem] text-soft">{[s.merchant, s.topic && TOPIC[s.topic as keyof typeof TOPIC], s.minutes && plural(s.minutes, "minute"), day(s.published_at)].filter(Boolean).join(" · ")}</p></li>;
}
