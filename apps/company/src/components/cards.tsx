import type { Row } from "@afrivexis/shared";
import { Icon } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";

/** Items that staff edit: a title, a short text and, when there is a page about it, its address. */
export function Cards({ items, level = 3 }: { items?: Row[]; level?: 2 | 3 }) {
  const Title = level === 2 ? "h2" : "h3";
  return <ul className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 lg:gap-4">
    {(items ?? []).map((x) => <li key={x.title} className={`card flex flex-col gap-2 lg:p-5 ${x.url ? "card-link" : ""}`}>
      <Title className="font-head text-[1.1rem] font-semibold leading-snug">{x.url ? <Link href={x.url} className="cover">{x.title}</Link> : x.title}</Title>
      <p className="text-soft">{x.text}</p>
    </li>)}
  </ul>;
}

/** Items with a gold tick. */
export const Ticks = ({ items }: { items?: Row[] }) => <ul className="mt-5 grid gap-5 md:grid-cols-2">
  {(items ?? []).map((x) => <li key={x.title} className="tick">
    <Icon name="shield-checkmark-outline" />
    <p><strong className="block">{x.title}</strong><span className="text-soft">{x.text}</span></p>
  </li>)}
</ul>;
