import { expect, test, type APIRequestContext } from "@playwright/test";

/** The website without its backend: E2E_OFFLINE_URL points at a production build made without the NEXT_PUBLIC_ settings. */
const SITE = process.env.E2E_OFFLINE_URL;
test.skip(!SITE, "needs a website built without a backend");
test.use({ baseURL: SITE });

/** Opens every page that a visitor can reach from the first one, and gives back what was opened. */
async function crawl(request: APIRequestContext) {
  const seen = new Set(["/"]), queue = ["/"], shapes: Record<string, number> = {}, wrong: string[] = [], opened: string[] = [];
  const visit = async (path: string) => {
    const r = await request.get(path), html = await r.text(), at = new URL(r.url()).pathname, main = html.split("<main")[1]?.split("</main>")[0] ?? "";
    opened.push(path);
    if (r.status() !== 200) wrong.push(`${path} answered ${r.status()}`);
    if (!/<h1[^>]*>[^<]/.test(main)) wrong.push(`${path} has no heading`);
    if (at === "/soon" && !/^\/(account|orgs|messages|people|assistant|support|groups\/|impact\/|results|delete-account|rfqs|recover|reset-password|soon)/.test(path)) wrong.push(`${path} only says that it opens soon`);
    for (const [, href] of html.matchAll(/<a [^>]*?href="(\/[^"#]*)/g)) {
      const next = href.replace(/&amp;/g, "&"); if (seen.has(next)) continue; seen.add(next);
      // A few of each kind of filter and listing are enough.
      const u = new URL(next, "http://x"), shape = u.pathname.replace(/[0-9a-f-]{36}/, "ID") + [...u.searchParams.keys()].join(); shapes[shape] = (shapes[shape] ?? 0) + 1;
      if (shapes[shape] <= 3) queue.push(next);
    }
  };
  while (queue.length) await Promise.all(queue.splice(0, 6).map(visit));
  expect(wrong).toEqual([]);
  return opened;
}

test("every link on the platform opens a page with something to read", async ({ request }) => {
  test.setTimeout(180_000);
  const opened = await crawl(request);
  for (const p of ["/learn/choose-an-idea", "/feed", "/legal/terms", "/opportunities?category=procurement", "/help/stay-safe", "/countries/ZA"]) expect(opened).toContain(p);
});

test("someone finds a tender, reads it and reaches its documents", async ({ page }) => {
  await page.goto("/"); await page.getByRole("navigation", { name: "Kinds of opportunity" }).getByRole("link", { name: "Tenders" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Tenders");
  const first = page.locator("main .rows h3 a").first(), title = await first.innerText(); await first.click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
  await expect(page.getByRole("link", { name: /original/i }).first()).toHaveAttribute("href", /^https:\/\/www\.etenders\.gov\.za/);
  await page.goto("/opportunities?q=zzzznothing"); await expect(page.getByText("0 listings")).toBeVisible();
});

test("lessons, the plan and the menu work, and a form that cannot be sent is not shown", async ({ page }) => {
  const errors: string[] = []; page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 360, height: 800 }); await page.goto("/"); await page.getByRole("button", { name: "Menu" }).click();
  await page.locator("#menu").getByRole("link", { name: "Learn" }).click(); await page.getByRole("link", { name: /^Choose an idea worth testing/ }).click();
  await expect(page.getByRole("heading", { name: "Write it in one sentence" })).toBeVisible();
  await page.goto("/impact"); await expect(page.getByText("Read everything here for free")).toBeVisible(); await expect(page.locator("main ol details")).toHaveCount(10);
  await page.goto("/trade?made_in=ZA&to=KE"); await expect(page.getByRole("heading", { name: "From South Africa to Kenya" })).toBeVisible(); await expect(page.locator("main .box").first()).toContainText("May lower customs duty");
  await page.goto("/sectors/textiles"); await expect(page.locator("main a[href^='/gaps/']").first()).toBeVisible(); await expect(page.locator("main a[href='/gaps/chicken']")).toHaveCount(0);
  await page.goto("/gaps/furniture"); await expect(page.locator("main").getByText(/\d+ open tenders? in/)).toBeVisible();
  await page.goto("/contact"); await expect(page.locator("main form")).toHaveCount(0);
  await page.goto("/account"); await expect(page.getByRole("heading", { level: 1 })).toContainText("opening soon");
  expect(errors).toEqual([]);
});

test.describe("the company website", () => {
  test.skip(!process.env.E2E_OFFLINE_COMPANY_URL, "needs the company website built without a backend");
  test.use({ baseURL: process.env.E2E_OFFLINE_COMPANY_URL });

  test("every link on it opens a page with something to read", async ({ request }) => {
    const opened = await crawl(request);
    for (const p of ["/about", "/about/founder", "/solutions", "/africa", "/investors", "/partners", "/offices", "/governments", "/institutions", "/contact"]) expect(opened).toContain(p);
  });
});
