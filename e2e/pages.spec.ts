import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { as, PORTAL } from "./help";

const PUBLIC = ["/", "/opportunities", "/companies", "/products", "/products?q=maize", "/sell-to-africa", "/transport", "/transport?from=durban&mode=road", "/transport?mode=air", "/transport?mode=clearing", "/companies/demo-gateway-forwarding", "/transport/rules", "/mining-oil-gas", "/mining-oil-gas/rules", "/companies/demo-ridge-minerals", "/companies/demo-inland-rail", "/farmers", "/farmers?kind=vegetables&handover=collect", "/farmers/rules", "/farmers/rules?kind=eggs", "/companies/demo-valley-growers", "/trade", "/trade?made_in=ZA&to=KE", "/trade?made_in=IN&to=ZA", "/sectors", "/sectors/logistics", "/sectors/water", "/sectors/health", "/sectors/aviation", "/investment", "/learn", "/learn/how-investing-works", "/money", "/gaps", "/gaps?sector=manufacturing", "/gaps/clothing", "/gaps/wool", "/gaps/homes", "/sectors/manufacturing", "/guides", "/start", "/youth", "/future", "/learn/when-life-is-heavy", "/campaigns", "/news", "/news/demo-how-to-price-what-you-make", "/work", "/work/demo-desks-for-six-classrooms", "/companies/demo-furniture-works", "/legal/job-rules", "/countries", "/countries/ZA", "/countries/KE", "/readiness", "/events", "/governments", "/institutions", "/about", "/about/founder", "/verification", "/safety", "/results", "/help", "/legal", "/legal/privacy", "/pricing", "/partners", "/offices", "/contact", "/support", "/recover", "/sign-in", "/sign-up", "/delete-account"];
const MEMBER = ["/account", "/account/profile", "/account/notifications", "/account/security", "/account/privacy", "/account/saved", "/account/results", "/account/invoices", "/messages", "/people", "/groups", "/impact", "/impact/ideas", "/impact/skills", "/impact/mentors", "/assistant"];
const ORG = ["", "/matches", "/saved", "/readiness", "/bids", "/compliance", "/company", "/verification", "/transport", "/extractives", "/farming", "/connections", "/rfqs", "/rfqs/new", "/quotations", "/listings", "/stories", "/stories/new", "/projects", "/projects/new", "/showcases", "/showcases/new", "/events", "/results", "/team", "/plan", "/invoices", "/sales", "/sales/new", "/sales/clients", "/sales/details", "/sales/received", "/activity", "/settings"];
const MERCHANT = ["/portal", "/portal/post", "/portal/posts", "/portal/investors", "/orgs", "/orgs/new"];
const ADMIN = ["", "/content", "/content/new", "/site", "/notices", "/languages", "/inbox", "/users", "/organisations", "/cases", "/regions", "/offices", "/workforce", "/access", "/roles", "/roles/chief_executive", "/security", "/support", "/support/replies", "/support/results", "/support/settings", "/finance", "/invoices", "/invoices/company", "/sponsored", "/email", "/tasks", "/announcements", "/partners", "/features", "/plans", "/sectors", "/industry-facts", "/countries", "/trade", "/gaps", "/transport", "/extractives", "/farming", "/compliance", "/audit", "/health", "/diligence", "/campaigns", "/stories", "/projects", "/showcases", "/products", "/reviews"];

/** Fits the screen, has no script errors, and passes the automatic WCAG 2.2 AA rules. */
async function check(page: Page, path: string, width: number) {
  const errors: string[] = []; page.on("pageerror", (e) => errors.push(e.message)); page.on("console", (m) => { if (m.type() === "error" && !m.text().startsWith("Blocked script execution in 'about:srcdoc'")) errors.push(m.text()); }); // the email preview refuses every script, also the ones of this check
  await page.setViewportSize({ width, height: 800 }); await page.emulateMedia({ colorScheme: width === 768 ? "dark" : "light" }); const r = await page.goto(path); expect.soft(r?.status(), path).toBe(200);
  await page.waitForFunction(() => !document.querySelector(".skeleton")); await expect.soft(page.locator("h1"), `${path}: one main heading`).toHaveCount(1);
  expect.soft(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${path} at ${width}: sideways scroll`).toBeLessThanOrEqual(0);
  if (width < 1000) { const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze(); expect.soft(violations.map((v) => `${path}: ${v.id}: ${v.nodes[0].html.slice(0, 160)}`)).toEqual([]); }
  expect.soft(errors, path).toEqual([]); await page.close();
}
// A phone, a tablet in dark mode, a small laptop and a computer. The rules for contrast run in both light and dark.
for (const width of [360, 768, 1024, 1280]) {
  test(`public pages at ${width}`, async ({ page }) => { test.setTimeout(240_000); for (const p of PUBLIC) await check(await page.context().newPage(), p, width); });
  test(`member pages at ${width}`, async ({ browser }) => { test.setTimeout(120_000); const c = (await as(browser, "owner")).context(); for (const p of MEMBER) await check(await c.newPage(), p, width); });
  test(`organisation pages at ${width}`, async ({ browser }) => { test.setTimeout(120_000); const page = await as(browser, "owner"); await page.goto("/orgs"); const base = await page.locator("main a[href^='/orgs/']:not([href='/orgs/new'])").first().getAttribute("href"); for (const p of ORG) await check(await page.context().newPage(), base + p, width); });
  test(`a seller from abroad at ${width}`, async ({ browser }) => { const page = await as(browser, "seller"); await page.goto(`${PORTAL}/orgs`); const base = PORTAL + await page.locator("main a[href^='/orgs/']:not([href='/orgs/new'])").first().getAttribute("href"); for (const p of ["", "/selling", "/company", "/verification", "/connections", "/quotations", "/plan"]) await check(await page.context().newPage(), base + p, width); for (const p of ["/portal", "/portal/post", "/orgs/new?from=abroad", "/products"]) await check(await page.context().newPage(), PORTAL + p, width); });
  test(`merchant portal at ${width}`, async ({ page, browser }) => { await check(await page.context().newPage(), `${PORTAL}/portal`, width); const c = (await as(browser, "owner")).context(); for (const p of MERCHANT) await check(await c.newPage(), PORTAL + p, width); });
  test(`admin pages at ${width}`, async ({ browser }) => { test.setTimeout(240_000); const c = (await as(browser, "admin")).context(); for (const p of ADMIN) await check(await c.newPage(), `/admin${p}`, width); });
}

test("someone picks light or dark, and it stays", async ({ browser }) => {
  const page = await (await browser.newContext({ colorScheme: "light", viewport: { width: 1280, height: 800 } })).newPage(), back = () => page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor), DARK = "rgb(10, 20, 40)", LIGHT = "rgb(255, 255, 255)";
  await page.goto("/pricing"); expect(await back()).toBe(LIGHT);
  await page.getByRole("button", { name: "Change to dark mode" }).click(); await expect.poll(back).toBe(DARK);
  await page.goto("/help"); expect(await back()).toBe(DARK); await expect(page.getByLabel("Colours")).toHaveValue("dark");
  await page.getByLabel("Colours").selectOption("auto"); await expect.poll(back).toBe(LIGHT); await page.emulateMedia({ colorScheme: "dark" }); await expect.poll(back).toBe(DARK);
});
