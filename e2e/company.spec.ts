import { expect, test } from "@playwright/test";
import { COMPANY, SITE } from "./help";

test("the company website introduces Afrivexis and leads to the platform", async ({ page }) => {
  await page.goto(COMPANY);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Business intelligence and opportunity for Africa");
  await expect(page.getByRole("heading", { name: "Our vision" })).toBeVisible();
  const facts = JSON.parse((await page.locator('script[type="application/ld+json"]').textContent())!);
  expect(facts).toMatchObject({ "@type": "Organization", name: "Afrivexis", url: COMPANY });
  await page.getByRole("main").getByRole("link", { name: "Open the platform" }).click();
  await expect(page).toHaveURL(`${SITE}/`);
});

test("old links lead to the address that has the page now", async ({ request }) => {
  const lands = async (from: string, to: string) => {
    const r = await request.get(from);
    expect(r.status(), from).toBe(200);
    expect(r.url(), from).toBe(to);
  };
  await lands(`${SITE}/about/founder`, `${COMPANY}/about/founder`);
  await lands(`${SITE}/governments?from=email`, `${COMPANY}/governments?from=email`);
  await lands(`${COMPANY}/opportunities?q=road`, `${SITE}/opportunities?q=road`);
  await lands(`${COMPANY}/legal/terms`, `${SITE}/legal/terms`);
});

test("search engines find each page at one address", async ({ request }) => {
  const map = await (await request.get(`${COMPANY}/sitemap.xml`)).text();
  for (const p of ["/about", "/solutions", "/africa", "/investors"]) expect(map).toContain(`<loc>${COMPANY}${p}</loc>`);
  expect(map).not.toContain("/opportunities");
  expect(await (await request.get(`${SITE}/sitemaps/main.xml`)).text()).not.toContain("/about");
  for (const at of [SITE, COMPANY]) expect(await (await request.get(`${at}/contact`)).text()).toContain(`rel="canonical" href="${COMPANY}/contact"`);
});

test("a visitor writes to the company", async ({ page }) => {
  await page.goto(`${COMPANY}/contact?topic=partnership`);
  await page.getByLabel("Your name").fill("Demo Partner");
  await page.getByLabel("Your email").fill("partner@example.com");
  await page.getByLabel("Your message").fill("We would like to work with you.");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText("We have your message")).toBeVisible();
});
