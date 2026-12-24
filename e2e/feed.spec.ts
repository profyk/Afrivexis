import { expect, test } from "@playwright/test";
import { ADMIN, as, country, dialog, PORTAL, unique } from "./help";

test("a visitor reads the news feed, chooses a kind and shares a post", async ({ page }) => {
  await page.goto("/"); await page.getByRole("link", { name: "Open the news feed" }).click(); await expect(page.getByRole("heading", { level: 1, name: "News feed" })).toBeVisible();
  const posts = page.getByRole("list", { name: "Posts" }).getByRole("article"); await expect(posts.first()).toBeVisible(); expect(await posts.count()).toBeGreaterThan(10);
  const before = await posts.count(), cards = async () => new Set(await posts.getByRole("heading", { level: 2 }).allInnerTexts());
  await page.getByRole("link", { name: "Show older posts" }).click(); await expect.poll(() => posts.count()).toBeGreaterThan(before); await expect(page).toHaveURL(/\/feed$/); expect((await cards()).size).toBeGreaterThan(before - 2);
  await page.getByRole("navigation", { name: "Kind of post" }).getByRole("link", { name: "Products and harvests" }).click(); await expect(posts.filter({ hasText: "From the farm" }).first()).toBeVisible(); await expect(posts.filter({ hasText: "Lesson" })).toHaveCount(0);
  await expect(posts.first().getByRole("link", { name: /^Share by WhatsApp/ })).toHaveAttribute("href", /wa\.me\/\?text=.*http/);
  await page.getByRole("navigation", { name: "Whose feed" }).getByRole("link", { name: "Following" }).click(); await expect(page.getByText("Follow the businesses you care about")).toBeVisible();
});

test("the feed works without scripts", async ({ browser }) => {
  const page = await (await browser.newContext({ javaScriptEnabled: false })).newPage(); await page.goto("/feed?show=learn"); const first = await page.getByRole("article").first().getByRole("heading").innerText();
  await page.getByRole("link", { name: "Show older posts" }).click(); await expect(page.getByRole("article").first()).toBeVisible(); expect(await page.getByRole("article").first().getByRole("heading").innerText()).not.toBe(first);
});

test("someone saves, hides and follows, and finds it again", async ({ browser }) => {
  const page = await as(browser, "youth"), posts = page.getByRole("list", { name: "Posts" }).getByRole("article"); await page.goto("/feed?show=work");
  const card = posts.filter({ hasText: "Demo Furniture Works" }).first(), title = await card.getByRole("heading").innerText(); await card.getByRole("button", { name: `Save: ${title}` }).click(); await expect(card.getByRole("button", { name: `Saved: ${title}` })).toBeVisible();
  await page.goto("/account/saved"); const kept = page.getByRole("article").filter({ hasText: title }); await expect(kept).toBeVisible(); await kept.getByRole("button", { name: `Saved: ${title}` }).click(); await expect(kept).toHaveCount(0);

  await page.goto("/feed?show=offers"); const cargo = posts.filter({ hasText: "Demo Highveld Air Cargo" }).first(), name = await cargo.getByRole("heading").innerText();
  await cargo.getByRole("button", { name: /^More choices/ }).click(); await cargo.getByRole("button", { name: "Hide this post" }).click(); await expect(page.getByText("You won’t see this post again.")).toBeVisible(); await page.getByRole("button", { name: "Undo" }).click(); await expect(page.getByRole("heading", { name })).toBeVisible();

  await page.goto("/companies/demo-road-builders"); const follow = page.getByRole("button", { name: /^Follow/ }); await expect(follow).toHaveText("Follow"); await follow.click(); await expect(follow).toHaveText("Following. Press to stop");
  await page.goto("/feed?view=following"); await expect(posts.filter({ hasText: "Demo Road Builders" }).first()).toBeVisible(); await expect(posts.filter({ hasText: "Demo Highveld Air Cargo" })).toHaveCount(0);
  await page.getByRole("button", { name: "Stop following Demo Road Builders" }).first().click(); await expect(page.getByRole("list", { name: "Merchants you follow" }).getByText("Demo Road Builders")).toHaveCount(0);
});

test("someone chooses topics, sees why a post is there, and erases what the feed learned", async ({ browser }) => {
  const page = await as(browser, "youth"), posts = page.getByRole("list", { name: "Posts" }).getByRole("article"), on = page.getByRole("button", { name: "Switch it on" }), off = page.getByRole("button", { name: "Switch it off" });
  await page.goto("/account/feed"); await expect(on.or(off)).toBeVisible(); if (await on.isVisible()) { await on.click(); await expect(off).toBeVisible(); }
  await page.getByRole("checkbox", { name: "Tenders", exact: true }).check(); await page.getByRole("checkbox", { name: "Starting a business" }).check(); await page.getByRole("button", { name: "Save" }).click(); await expect(page.getByText("Saved. Your feed follows in a moment.")).toBeVisible();

  // Opening the feed leads to one's own, and the chosen topics come first with the reason.
  await expect(async () => { await page.goto("/feed"); await expect(page).toHaveURL(/view=for_you/); await expect(posts.first()).toContainText("You chose", { timeout: 3000 }); }).toPass({ timeout: 30_000 });
  await posts.first().getByRole("button", { name: /^More choices/ }).click(); await expect(posts.first().getByText("Why am I seeing this?")).toBeVisible();
  await page.getByRole("navigation", { name: "Whose feed" }).getByRole("link", { name: "Everything" }).click(); await expect(page).toHaveURL(/view=all/); await expect(posts.first()).toBeVisible();

  // The feed learns from what is opened, says so, and forgets on request.
  for (let i = 0; i < 4; i++) { await page.goto("/feed?show=learn&view=all"); const told = page.waitForResponse((r) => r.url().endsWith("/feed/signals")); await posts.nth(i).getByRole("heading").getByRole("link").click(); expect((await told).ok()).toBe(true); }
  const forget = page.getByRole("button", { name: /^Forget (?!everything)/ }); await expect(async () => { await page.goto("/account/feed"); await expect(forget.first()).toBeVisible({ timeout: 3000 }); }).toPass({ timeout: 30_000 });
  await page.getByRole("button", { name: "Forget everything" }).click(); await dialog(page).getByRole("button", { name: "Forget everything" }).click(); await expect(page.getByText("Nothing yet")).toBeVisible();
  await off.click(); await expect(page.getByRole("heading", { name: "Personalising is off" })).toBeVisible(); await page.goto("/feed?view=for_you"); await expect(page.getByText("You switched personalising off")).toBeVisible(); await expect(posts.first()).toBeVisible();
});

test("our team tunes the feed for one country and tries it with a made-up person", async ({ browser }) => {
  const page = await as(browser, "admin"); await page.goto(`${ADMIN}/admin/feed`); await page.getByRole("button", { name: "How it chooses" }).click(); await expect(page.getByText("The feed worker is running")).toBeVisible();
  const kenya = page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: "Kenya" }) }), d = dialog(page);
  await page.getByRole("button", { name: "Add rules for a country" }).click(); await country(d.getByRole("combobox", { name: "Country", exact: true }), "Kenya"); await d.getByLabel(/^Closing soon/).fill("40"); await d.getByLabel(/^Reason/).fill("Try-out for a test"); await d.getByRole("button", { name: "Save" }).click(); await expect(kenya).toContainText("40");
  await kenya.getByRole("button", { name: "Remove" }).click(); await d.getByLabel(/^Reason/).fill("Test is over"); await d.getByRole("button", { name: "Save" }).click(); await expect(kenya).toHaveCount(0);
  await page.getByRole("checkbox", { name: "Tenders", exact: true }).check(); await page.getByRole("button", { name: "Show the feed" }).click(); await expect(page.getByRole("listitem").filter({ hasText: "Chosen topics (Tenders)" }).first()).toContainText("points");
});

test("a second person publishes news from outside, and our team takes it out again", async ({ browser }) => {
  const id = unique(), title = `Demo: Border post opens at night ${id}`, writer = await as(browser, "editor"), page = await as(browser, "admin");
  await writer.goto(`${ADMIN}/admin/feed`); await writer.getByRole("button", { name: "Add a headline" }).click(); const d = dialog(writer);
  await d.getByLabel("Headline").fill(title); await d.getByLabel("Who published it").fill("Demo Newspaper"); await d.getByLabel("Link to the article").fill(`https://example.org/${id}`); await d.getByLabel("Why it matters").fill("Trucks may wait less. Made up for a test."); await d.getByLabel("Date of the article").fill(new Date().toISOString().slice(0, 10)); await d.getByRole("button", { name: "Save" }).click();
  await expect(writer.getByRole("listitem").filter({ hasText: title })).toContainText("Draft");

  await page.goto(`${ADMIN}/admin/feed`); const row = page.getByRole("listitem").filter({ hasText: title }); await row.getByRole("button", { name: "Publish" }).click(); const p = dialog(page);
  await p.getByLabel("Reason").fill("Read it, all correct"); await p.getByRole("button", { name: "Save" }).click(); await expect(page.getByText("Confirm that you opened the link").first()).toBeVisible();
  await p.getByLabel(/I opened the link/).check(); await p.getByRole("button", { name: "Save" }).click(); await expect(row).toContainText("Live");

  await page.getByRole("button", { name: "In the feed now" }).click(); const card = page.getByRole("article").filter({ hasText: title }); await expect(card.getByRole("link", { name: title })).toHaveAttribute("href", `https://example.org/${id}`);
  await card.getByRole("button", { name: "Take out" }).click(); await dialog(page).getByLabel("Reason").fill("Only a test"); await dialog(page).getByRole("button", { name: "Save" }).click(); await expect(card).toHaveCount(0);
  await page.getByRole("button", { name: "Taken out" }).click(); await expect(page.getByRole("listitem").filter({ hasText: title })).toContainText("Only a test");
});

test("a merchant sees how many follow", async ({ browser }) => { const page = await as(browser, "owner"); await page.goto(`${PORTAL}/portal`); await expect(page.getByText(/^Followers?(,|$)/)).toBeVisible(); });
