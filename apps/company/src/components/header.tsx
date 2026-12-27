"use client";
import { Bar, type Item } from "@afrivexis/ui/header";
import { SITE } from "@afrivexis/ui/lib/env";

const MAIN: Item[] = [["/about", "About"], ["/solutions", "Solutions"], ["/africa", "Where we work"], ["/partners", "Partners"], ["/investors", "Investors"], ["/contact", "Contact"]];
const MORE: Item[] = [["/about/founder", "Our founder"], ["/governments", "For governments"], ["/institutions", "For institutions"], ["/offices", "Our offices"]];

export const Header = () => <Bar aside={[SITE, "Open the platform"]} main={MAIN} mine={[]} more={MORE} />;
