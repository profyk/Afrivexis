import type { ReactNode } from "react";
import { Icon } from "@afrivexis/ui/icon";
import Link from "@afrivexis/ui/link";
import { ThemeButton } from "@afrivexis/ui/theme";

const RULES: [icon: string, text: string][] = [["mail-open-outline", "By invitation only"], ["phone-portrait-outline", "Two-step sign-in"], ["reader-outline", "Every change is recorded"]];

/** The way in for staff. The page has its own frame, so the usual header and footer stay away (see globals.css). */
export function Door({ children }: { children: ReactNode }) {
  return <div className="door on-navy relative isolate flex min-h-dvh flex-col overflow-hidden bg-navy text-white">
    <img src="/brand/africa.svg" alt="" width={612} height={638} className="door-map skip-low pointer-events-none absolute -z-10 max-w-none" />
    <div className="wrap flex h-[4.5rem] items-center justify-between"><Link href="/sign-in" className="flex items-center gap-3"><img src="/brand/mark-dark.webp" alt="" width={50} height={30} className="h-[30px] w-auto" /><span className="font-head text-[1.25rem] font-semibold tracking-tight">Afrivexis</span><span className="rounded-[6px] bg-gold px-2 py-0.5 text-[.85rem] font-semibold text-on-gold">Admin</span></Link><ThemeButton className="bg-navy hover:!bg-white/15" /></div>
    <div className="wrap flex grow flex-col justify-center gap-6 pb-8 pt-2">
      <p className="font-head max-w-[11ch] text-[clamp(2.1rem,1.6rem+2.4vw,3.3rem)] lg:max-w-[20ch] font-semibold leading-[1.05] tracking-tight text-balance">Keep every listing worth trusting</p>
      <div className="door-card w-full max-w-md rounded-[14px] bg-surface text-ink">{children}</div>
      <ul className="flex max-w-xl flex-wrap gap-x-7 gap-y-2 text-[.975rem] text-[#dbe4f5]">{RULES.map(([icon, text]) => <li key={text} className="flex items-center gap-2"><Icon name={icon} className="size-5 text-gold" />{text}</li>)}</ul>
    </div>
    <div aria-hidden="true" className="weave" />
  </div>;
}
