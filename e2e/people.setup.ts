import { test } from "@playwright/test";
import { remember } from "./help";
for (const [who, staff] of [["owner", false], ["buyer", false], ["youth", false], ["seller", false], ["admin", true], ["research", true], ["review", true], ["ceo", true], ["support", true], ["editor", true], ["money", true]] as const) test(`sign in ${who}`, ({ browser }) => remember(browser, who, staff));
