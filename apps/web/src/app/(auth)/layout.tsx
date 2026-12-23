import type { ReactNode } from "react";
import { GetApp } from "@afrivexis/ui/get-app";
import { site } from "@afrivexis/ui/lib/server";

/** Joining and signing in on the website: the form on one side, the phone app on the other. */
export default async function Layout({ children }: { children: ReactNode }) {
  const { fields } = await site();
  return <div className="-mb-16 grid lg:grid-cols-[1fr_.85fr]"><div className="flex flex-col justify-center lg:py-4">{children}</div>
    <aside className="on-navy bg-navy text-white"><div className="top-16 flex flex-col overflow-clip px-6 py-10 lg:sticky lg:h-[calc(100dvh-4rem)] lg:min-h-[38rem] lg:px-12 lg:pb-0 lg:pt-12">
      <h2 className="font-head max-w-[16ch] text-[clamp(1.7rem,1.2rem+1.6vw,2.5rem)] text-white">Africa’s opportunities, in your pocket</h2><p className="mb-6 mt-3 max-w-md text-[#dbe4f5]">The phone app has the same account, the same alerts and the same listings.</p><GetApp fields={fields} dark />
      <div aria-hidden="true" className="skip-low relative mt-10 hidden grow lg:block">{[["find", "left-[38%] top-14"], ["home", "left-0 top-0"]].map(([n, at]) => <img key={n} src={`/brand/app-${n}.webp`} alt="" width={468} height={982} className={`absolute ${at} w-[52%] max-w-[17rem] rounded-[1.9rem] border-[7px] border-[#0a1428] shadow-2xl`} />)}</div>
    </div></aside></div>;
}
