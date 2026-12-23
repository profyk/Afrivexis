import type { Row } from "@afrivexis/shared";
import { Icon } from "./icon";

/** The two stores. Staff fill in the links under Website text, Phone app. Until then each one says that it is coming. */
export function GetApp({ fields, dark }: { fields: Row; dark?: boolean }) {
  const look = `flex min-h-14 items-center gap-3 rounded-[10px] border px-4 py-2 ${dark ? "border-white/40 text-white" : "border-edge bg-surface text-ink"}`;
  return <ul className="flex flex-wrap gap-3">{([["App Store", "iPhone and iPad", fields["app.ios_url"]], ["Google Play", "Android", fields["app.android_url"]]] as const).map(([store, device, url]) => {
    const inside = <><Icon name="phone-portrait-outline" className="size-7" /><span className="leading-tight"><span className="font-head block font-semibold">{store}</span><span className={`text-[.875rem] ${dark ? "text-[#dbe4f5]" : "text-soft"}`}>{url ? `Download for ${device}` : "Coming soon"}</span></span></>;
    return <li key={store}>{url ? <a href={url} className={`${look} hover:border-gold`}>{inside}</a> : <div className={`${look} border-dashed`}>{inside}</div>}</li>;
  })}</ul>;
}
