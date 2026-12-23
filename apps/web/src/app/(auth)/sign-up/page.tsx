import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthBox, SignUp } from "@afrivexis/ui/auth";
import { Icon } from "@afrivexis/ui/icon";
import { joinAs } from "@afrivexis/ui/lib/places";
export const metadata: Metadata = { title: "Join free", alternates: { canonical: "/sign-up" } };
export default function Page() {
  return <AuthBox title="Join free" intro="Get alerts, save listings and learn. It takes about a minute, and you need to be 18 or older.">
    <a href={joinAs()} className="card card-link mb-6 flex items-center gap-4 !bg-sun"><Icon name="storefront-outline" className="size-7 text-bronze" /><span className="grow"><span className="font-head block font-semibold">Are you a merchant or investor?</span><span className="text-[.95rem]">Sell, hire, post or invest: join in the merchant portal.</span></span><Icon name="arrow-forward-outline" className="size-5" /></a>
    <Suspense><SignUp /></Suspense></AuthBox>;
}
