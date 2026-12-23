"use client";
import { useApp } from "@afrivexis/ui/client";
import { Bar, type Item } from "@afrivexis/ui/header";
import { memberMenu } from "@afrivexis/ui/lib/menu";

export function Header() {
  const { me, meta: { features: f }, t } = useApp();
  const main: Item[] = [["/portal/post", "Post something"], ["/portal/posts", "My posts"], ["/opportunities", t("nav.opportunities")], ...(f.companies ? [["/companies", t("nav.companies")] as Item] : []), ...(f.investor_directory ? [["/investment", t("nav.investment")] as Item] : [])];
  return <Bar name="Merchant" main={main} mine={[["/portal", "Portal home"], ...memberMenu(me, f, t)]} more={[["/", "Afrivexis website"]]} />;
}
