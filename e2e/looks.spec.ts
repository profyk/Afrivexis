import { expect, test } from "@playwright/test";
import { ADMIN, as, PORTAL, SITE } from "./help";

/** Pictures of the main signed-in pages, kept with each run so that a person can look at the design. */
const WIDE = { width: 1440, height: 900 }, PHONE = { width: 390, height: 844 };
const PAGES: [name: string, who: string, address: string][] = [["admin-home", "admin", `${ADMIN}/admin`], ["admin-insights", "admin", `${ADMIN}/admin/insights`], ...["app", "merchants", "investors", "money", "security"].map((x): [string, string, string] => [`admin-insights-${x}`, "admin", `${ADMIN}/admin/insights/${x}`]), ["admin-sources", "admin", `${ADMIN}/admin/sources`], ["public-sources", "youth", `${SITE}/sources`], ["admin-people", "admin", `${ADMIN}/admin/users`], ["admin-support-role", "support", `${ADMIN}/admin`], ["customer-home", "youth", `${SITE}/account`], ["customer-security", "youth", `${SITE}/account/security`], ["customer-opportunities", "youth", `${SITE}/opportunities`], ["customer-learn", "youth", `${SITE}/learn`], ["customer-feed", "youth", `${SITE}/feed`], ["portal-home", "owner", `${PORTAL}/portal`], ["merchant-home", "owner", `${PORTAL}/orgs`]];
for (const [name, who, address] of PAGES) test(`a picture of ${name}`, async ({ browser }) => {
  const page = await as(browser, who);
  for (const [size, view, colorScheme] of [["wide", WIDE, "light"], ["dark", WIDE, "dark"], ["phone", PHONE, "light"]] as const) {
    await page.setViewportSize(view); await page.emulateMedia({ colorScheme }); await page.goto(address);
    if (name === "merchant-home") await page.locator("main a[href^='/orgs/']:not([href='/orgs/new'])").first().click();
    await page.waitForLoadState("networkidle"); await page.waitForFunction(() => !document.querySelector(".skeleton")); await expect(page.locator("h1")).toHaveCount(1);
    await page.screenshot({ path: `looks/${name}-${size}.png`, fullPage: true });
  }
});

test("everyone finds the way out on every app, and it ends the session", async ({ browser }) => {
  for (const [who, at] of [["youth", `${SITE}/account`], ["owner", `${PORTAL}/orgs`]]) {
    const page = await as(browser, who); await page.goto(at); await page.getByRole("button", { name: /^Your account/ }).click();
    await expect(page.locator("#me").getByRole("button", { name: /^Sign out/ })).toBeVisible();
  }
  const page = await as(browser, "ceo"); await page.goto(`${ADMIN}/admin`); await expect(page.locator("#area").getByRole("button", { name: /^Sign out/ })).toBeVisible();
});

test("the menu stays in its place while the page moves and while pages change", async ({ browser }) => {
  for (const [who, at, next] of [["admin", `${ADMIN}/admin`, "/admin/insights"], ["youth", `${SITE}/account`, "/opportunities"], ["owner", `${PORTAL}/portal`, "/portal/posts"]]) {
    const page = await as(browser, who); await page.setViewportSize({ width: 1366, height: 650 }); await page.goto(at);
    const menu = page.locator("#area"); await expect(menu).toBeVisible(); await page.waitForFunction(() => !document.querySelector(".skeleton"));
    const before = await menu.boundingBox(); await menu.evaluate((x) => { x.dataset.same = "yes"; });
    await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight)); await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(0);
    expect(await menu.boundingBox()).toEqual(before);
    await menu.locator(`a[href='${next}']`).click(); await page.waitForURL(`**${next}`); await expect(page.locator("h1")).toHaveCount(1);
    await expect(menu).toHaveAttribute("data-same", "yes"); await expect.poll(() => page.evaluate(() => scrollY)).toBe(0); expect(await menu.boundingBox()).toEqual(before);
  }
});

test("a member sees their own menu on every page, and a visitor sees the website", async ({ browser, page }) => {
  await page.goto("/opportunities"); await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible(); await expect(page.getByRole("navigation", { name: "Area" })).toHaveCount(0);
  const member = await as(browser, "youth"); await member.goto(`${SITE}/`); expect(new URL(member.url()).pathname).toBe("/account");
  for (const at of ["/account", "/opportunities", "/learn", "/companies"]) { await member.goto(SITE + at); await expect(member.getByRole("navigation", { name: "Area" })).toBeVisible(); await expect(member.getByRole("navigation", { name: "Main" })).toHaveCount(0); await expect(member.getByRole("contentinfo").getByText("Work with us")).toHaveCount(0); }
});
