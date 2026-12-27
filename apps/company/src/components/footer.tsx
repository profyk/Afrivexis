import { WideFooter, type LinkGroup } from "@afrivexis/ui/footer";

const GROUPS: LinkGroup[] = [
  ["Company", [["/about", "About Afrivexis"], ["/about/founder", "Our founder"], ["/africa", "Where we work"], ["/offices", "Our offices"], ["/investors", "Investor relations"], ["/contact", "Contact us"]]],
  ["Solutions", [["/solutions", "Products and services"], ["/governments", "Governments", "official_publishers"], ["/institutions", "Institutions"], ["/partners", "Partners"], ["/sell-to-africa", "Sell to Africa from abroad", "international_sellers"], ["/pricing", "Plans"]]],
  ["Platform", [["/opportunities", "Tenders and funding"], ["/companies", "Companies", "companies"], ["/learn", "Lessons"], ["/countries", "Country figures", "country_figures"], ["/portal", "Merchant portal"], ["/sign-in", "Sign in"]]],
  ["Trust", [["/verification", "How we check"], ["/safety", "Stay safe"], ["/results", "Our results", "results"], ["/help", "Help"], ["/legal", "Legal information"]]],
];

export const Footer = () => <WideFooter groups={GROUPS} />;
