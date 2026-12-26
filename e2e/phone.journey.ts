import { pathToFileURL } from "node:url";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const APP = pathToFileURL(process.env.APP_FILE ?? "../apps/mobile/dist/one-page.html").href;
/** Screens that were open before stay behind the current one, so we look only at the one in front. */
const front = (page: Page) => page.locator(":not([inert] *)");
const shown = (page: Page, text: string | RegExp) => page.getByText(text).filter({ visible: true }).and(front(page)).first();
const press = (page: Page, role: "button" | "link" | "radio" | "tab", name: string | RegExp) => page.getByRole(role, { name }).filter({ visible: true }).and(front(page)).first().click();
/** The screens along the bottom. */
const tab = (page: Page, name: string) => page.getByRole("tablist").getByText(name, { exact: true }).click();
const use = async (page: Page, name: RegExp) => { await press(page, "button", /Change account/); await press(page, "radio", name); await expect(page.getByRole("dialog")).toHaveCount(0); };
/** Nothing may stand past the right edge, and every colour must be easy to read. */
async function look(page: Page, screen: string) {
  await page.waitForTimeout(300);
  expect.soft(await page.evaluate(() => [...document.querySelectorAll("*")].filter((e) => { const r = e.getBoundingClientRect(); return !e.children.length && !!e.textContent?.trim() && r.width > 0 && r.left < innerWidth && r.right > innerWidth + 1; }).map((e) => e.textContent!.slice(0, 40)).filter((x) => !/^(Waiting for you|Live|In review|Drafts and hidden), \d+$/.test(x))), `${screen}: past the edge`).toEqual([]);
  const { violations } = await new AxeBuilder({ page }).withRules(["color-contrast"]).analyze();
  expect.soft(violations.flatMap((v) => v.nodes.map((n) => `${screen}: ${n.html.replace(/ (class|style)="[^"]*"/g, "").slice(0, 120)}`))).toEqual([]);
}
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => expect.soft(e.message, "an error in the app").toBe(""));
  await page.goto(APP); await press(page, "button", "Sign in"); await expect(shown(page, "Welcome back")).toBeVisible(); await press(page, "button", /^Sign in$/); await expect(shown(page, /^Hello,/)).toBeVisible();
});

test("a person sees what to do next and finds a kind of opportunity", async ({ page }) => {
  await expect(shown(page, "Your next steps")).toBeVisible(); await look(page, "home");
  await press(page, "link", "Tenders"); await expect(page.getByRole("heading", { name: "Tenders" }).filter({ visible: true }).first()).toBeVisible(); await look(page, "tenders");
});
test("a merchant sees who is waiting, and their own screens along the bottom", async ({ page }) => {
  await use(page, /Demo Furniture Works/);
  await expect(shown(page, "5 people are waiting for you")).toBeVisible(); await expect(shown(page, "Demo: 40 classroom tables")).toBeVisible(); await look(page, "merchant today");
  await tab(page, "Posts"); await expect(shown(page, "Demo: Double school desk")).toBeVisible(); await look(page, "posts");
  await press(page, "button", "Waiting for you, 2"); await expect(page.getByText("Demo: Double school desk").filter({ visible: true }).and(front(page))).toHaveCount(0);
  await tab(page, "Post"); await expect(shown(page, "What do you want to post?")).toBeVisible(); await look(page, "post");
});
test("an investor reads a business case and answers a business", async ({ page }) => {
  await use(page, /Demo Growth Fund/);
  await expect(shown(page, "2 businesses want to talk")).toBeVisible(); await look(page, "investor today");
  await tab(page, "Businesses"); await expect(shown(page, "Fits my page")).toBeVisible(); await expect(page.getByRole("link", { name: /Three more bakeries/ }).filter({ visible: true }).and(front(page))).toHaveCount(0);
  await press(page, "button", "All businesses"); await expect(page.getByRole("link", { name: /Three more bakeries/ }).filter({ visible: true }).and(front(page)).first()).toBeVisible(); await look(page, "businesses");
  await press(page, "link", /A second workshop/); await expect(shown(page, "What we checked")).toBeVisible(); await expect(shown(page, "Everything else is what the owners say themselves")).toBeVisible(); await look(page, "business case");
  await page.goBack(); await tab(page, "Contacts"); await press(page, "button", "Accept and talk"); await expect(shown(page, "Talking, 2")).toBeVisible(); await look(page, "contacts");
  await tab(page, "My page"); await expect(shown(page, "What you look for")).toBeVisible(); await look(page, "my page");
});
test("the chosen account is kept, and someone can go back to their own", async ({ page }) => {
  await use(page, /Demo Furniture Works/); await tab(page, "Account"); await expect(page.getByRole("radio", { name: /Demo Furniture Works/ }).filter({ visible: true }).and(front(page))).toBeChecked(); await look(page, "account");
  await press(page, "radio", /Personal: search/); await expect(shown(page, /^Hello,/)).toBeVisible(); await expect(page.getByRole("tablist").getByText("Learn", { exact: true })).toBeVisible();
});
