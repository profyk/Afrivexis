"use client";
import type { Key } from "@afrivexis/shared";
import { useApp } from "@afrivexis/ui/client";
import { Bar, type Item } from "@afrivexis/ui/header";
import { CONNECTED } from "@afrivexis/ui/lib/env";
import { joinAs } from "@afrivexis/ui/lib/places";
import { memberMenu } from "@afrivexis/ui/lib/menu";

/** The last part names the feature that must be switched on. */
const MAIN: [Key, string, string?][] = [["nav.opportunities", "/opportunities"], ["nav.companies", "/companies", "companies"], ["nav.sectors", "/sectors", "sector_pages"], ["nav.investment", "/investment", "investor_directory"], ["nav.learn", "/learn"], ["nav.start", "/start"]];

/** These pages also open while the backend is not online. */
const OPEN = ["minerals", "credit"];

export function Header() {
  const { me, meta: { features: f }, t } = useApp();
  const more: [string, string, string?][] = [["/future", "Shape your future"], ["/gaps", "Gaps to fill", "gaps"], ["/money", "Money skills"], ["/products", "Products and machinery", "companies"], ["/farmers", "Buy from farmers", "farming"], ["/minerals", "Africa’s minerals", "minerals"], ["/credit", "Get credit for your find or invention", "credit"], ["/transport", "Find transport", "transport"], ["/mining-oil-gas", "Mining, oil and gas", "extractives"], ["/portal", "Merchant portal"], ["/work", "Sites and finished work", "showcases"], ["/news", "Tutorials and news", "stories"], ["/events", t("nav.events"), "events"], ["/assistant", t("nav.assistant"), "assistant"], ["/countries", t("nav.countries"), "country_figures"]];
  return <Bar aside={[joinAs(), "Sell or invest"]} main={MAIN.filter(([, , k]) => !k || f[k]).map(([k, href]): Item => [href, t(k)])} mine={memberMenu(me, f, t)} more={more.filter(([, , k]) => !k || f[k] || (!CONNECTED && OPEN.includes(k))).map(([href, l]): Item => [href, l])} />;
}
