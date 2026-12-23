import { expect, test, type Page } from "@playwright/test";
import { ADMIN, as, code, dialog, link, PASSWORD, PORTAL, signIn, SITE, unique } from "./help";

/** The journeys that must always work, done the way a person does them. */
/** Opens a merchant account. The portal first asks about similar names. Gives back the address of the account. */
async function start(p: Page, name: string, kind = "registered", category = "Manufacturer") {
  await p.goto("/orgs/new"); await p.getByLabel("Name", { exact: true }).fill(name); await p.getByLabel("Who is it for?").selectOption(kind); await p.getByRole("checkbox", { name: category, exact: true }).check(); await p.getByRole("button", { name: "Open the account" }).click();
  const done = p.waitForURL(/\/portal\?org=[0-9a-f-]{36}/); await p.getByRole("button", { name: "None of these. Create mine" }).click({ timeout: 2500 }).catch(() => {}); await done; return `${PORTAL}/orgs/${new URL(p.url()).searchParams.get("org")}`;
}
const day = (n: number) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);
const orgUrl = async (p: Page, name: string) => { await p.goto("/orgs"); return (await p.getByRole("main").getByRole("link", { name }).first().getAttribute("href"))!; };

test("1, 2, 3 and 10: join, finish a lesson, start a business and invite a colleague with limited access", async ({ page, browser }) => {
  const id = unique(), email = `new-${id}@example.com`, mate = `mate-${id}@example.com`, name = `Nandi Bakery ${id}`;
  const join = async (p: Page, who: string, to: string) => {
    await p.getByLabel("Your name").fill(who); await p.getByLabel("Email").fill(to); await p.getByLabel("Password").fill(PASSWORD);
    await p.getByLabel("I am 18 or older").check(); await p.getByLabel(/I accept the/).check();
    await p.getByRole("main").getByRole("button", { name: "Join free" }).click(); await expect(p.getByText("Check your email")).toBeVisible();
  };
  await page.goto("/sign-up"); await join(page, "Nandi Demo", email);
  await page.goto(await link(email)); await page.getByRole("button", { name: "Confirm my email" }).click();
  await page.waitForURL("**/welcome"); await page.getByLabel("Entrepreneur").check(); await page.getByRole("button", { name: "Show me what fits" }).click();
  await page.waitForURL("**/impact");

  await page.goto("/learn"); await page.locator("main a[href^='/learn/']").first().click(); await page.getByRole("button", { name: "I finished this lesson" }).click();
  await expect(page.getByText("Your progress is saved")).toBeVisible();

  await signIn(page, email, undefined, PORTAL); const org = await start(page, name);

  await page.goto(`${org}/team`); await page.getByRole("button", { name: "Invite someone" }).click();
  await dialog(page).getByLabel("Email").fill(mate); await dialog(page).getByRole("checkbox", { name: /read/i }).first().check(); await dialog(page).getByRole("button", { name: "Send invitation" }).click();
  await expect(page.getByText(mate)).toBeVisible();

  const other = await (await browser.newContext()).newPage();
  await other.goto("/sign-up"); await join(other, "Mate Demo", mate); await other.goto(await link(mate)); await other.getByRole("button", { name: "Confirm my email" }).click(); await other.waitForURL("**/welcome");
  await other.goto("/account"); await other.getByRole("button", { name: "Join", exact: true }).click(); await expect(other.getByRole("button", { name: "Join", exact: true })).toHaveCount(0); await signIn(other, mate, undefined, PORTAL); await other.goto("/orgs"); await expect(other.getByRole("link", { name }).first()).toBeVisible();
  await other.goto(`${org}/team`); await expect(other.getByRole("button", { name: "Invite someone" })).toHaveCount(0);
});

test("4, 5, 11 and 12: research, publish, save, report and correct an opportunity", async ({ browser }) => {
  const title = `Demo: Repair of clinic roofs ${unique()}`, research = await as(browser, "research"), review = await as(browser, "review"), owner = await as(browser, "owner");
  await research.goto("/admin/opportunities/new"); await research.getByLabel("Where it comes from").selectOption({ label: "Official website of the issuing organisation" });
  await research.getByLabel("What are you sharing?").selectOption({ index: 1 }); await research.getByLabel("Type", { exact: true }).selectOption({ index: 1 });
  await research.getByLabel("Title", { exact: true }).fill(title); await research.getByLabel("Description").fill("This is a made-up demo record. Repair of roofs at three clinics.");
  await research.getByLabel("Organisation offering it").fill("Demo Department of Health"); await research.getByLabel("Link to the original notice").fill("https://example.org/notice");
  await research.getByLabel("Closes at").fill(`${day(20)}T11:00`); await research.getByRole("button", { name: "Save and send for review" }).click();
  await research.waitForURL(/opportunities\/[0-9a-f-]{36}/); const url = new URL(research.url()).pathname, id = url.split("/").pop();
  await expect(research.getByRole("button", { name: "Publish as verified" })).toHaveCount(0);

  await review.goto(url); await review.getByRole("button", { name: "Publish as verified" }).click(); const d = dialog(review);
  await d.getByLabel("I opened the original notice").check(); await d.getByLabel("I checked the dates and how to apply").check(); await d.getByLabel("Reason").fill("Same as the notice"); await d.getByRole("button", { name: "Save" }).click();
  await expect(review.getByText("Published.")).toBeVisible();

  await owner.goto(`/opportunities?q=${encodeURIComponent(title)}`); await owner.getByRole("link", { name: title }).first().click(); await owner.waitForURL(`**/opportunities/${id}`);
  await owner.getByRole("button", { name: "Save", exact: true }).click(); await expect(owner.getByRole("button", { name: /Press to remove/ })).toBeVisible();
  await owner.getByRole("button", { name: /report/i }).first().click(); await dialog(owner).getByLabel("Reason").selectOption("inaccurate"); const words = `The closing time moved ${unique()}`;
  await dialog(owner).getByLabel(/What did you see/).fill(words); await dialog(owner).getByRole("button", { name: "Send report" }).click(); await expect(owner.getByText("A person will look at this")).toBeVisible();

  await research.goto("/admin/reports"); const row = research.getByRole("listitem").filter({ hasText: words }); await row.getByRole("button", { name: "Decide" }).click();
  await dialog(research).getByLabel("What did you do?").selectOption("corrected"); await dialog(research).getByLabel(/Explain it/).fill("Thank you. We changed the closing time."); await dialog(research).getByRole("button", { name: "Save" }).click();
  await expect(row).toHaveCount(0);
  await owner.goto("/account/reports"); await expect(owner.getByText("We changed the closing time").first()).toBeVisible();
});

test("6, 7 and 8: ask for quotations, send one and choose it", async ({ browser }) => {
  const title = `Demo: 40 office desks ${unique()}`, buyer = await as(browser, "buyer"), owner = await as(browser, "owner"), base = await orgUrl(buyer, "Demo");
  await buyer.goto(`${base}/rfqs/new`); await buyer.getByLabel("What do you need?").fill(title); await buyer.getByLabel("Details").fill("Desks for a new office."); await buyer.getByLabel("Item", { exact: true }).fill("Desk"); await buyer.getByLabel("Quantity").fill("40");
  await buyer.getByLabel("Quotations close at").fill(`${day(10)}T12:00`); await buyer.getByRole("button", { name: "Save draft" }).click(); await buyer.waitForURL(/rfqs\/[0-9a-f-]{36}/); const url = new URL(buyer.url()).pathname;
  await buyer.getByLabel("Find a company to invite").fill("Furniture"); await buyer.getByRole("button", { name: "Invite", exact: true }).first().click(); await expect(buyer.getByText("Invited.").first()).toBeVisible();
  await buyer.getByRole("button", { name: "Publish" }).click(); await expect(buyer.getByText("Published.")).toBeVisible();

  const stranger = await as(browser, "youth"); await stranger.goto(url); await expect(stranger.getByText(title)).toHaveCount(0);

  await owner.goto(url); await owner.getByLabel("Price for one Desk").fill("1250"); await expect(owner.getByText(/50.000/).first()).toBeVisible(); await owner.getByLabel("Days to deliver").fill("14"); await owner.getByRole("button", { name: "Save quotation" }).click();
  await expect(owner.getByText("Your quotation was sent.")).toBeVisible();

  await buyer.reload(); await expect(buyer.getByText("You can choose a supplier after")).toBeVisible(); await buyer.getByRole("button", { name: "Shortlist" }).click(); await expect(buyer.getByText("Shortlisted").first()).toBeVisible();
  await buyer.getByRole("button", { name: "Cancel request" }).click(); await dialog(buyer).getByLabel(/Reason/).fill("Demo finished"); await dialog(buyer).getByRole("button", { name: "Cancel the request" }).click(); await expect(buyer.getByText("Cancelled").first()).toBeVisible();
});

test("9: a business asks for a check and gets a decision", async ({ page, browser }) => {
  const name = `Demo Checked Works ${unique()}`; await signIn(page, "youth@demo.test", undefined, PORTAL);
  const org = await start(page, name); await page.goto(`${org}/verification`); await page.getByRole("button", { name: "Ask for a check" }).click(); await dialog(page).getByLabel("Which level?").selectOption({ index: 1 });
  await dialog(page).getByLabel(/What should we check/).fill("Our phone number and email."); await dialog(page).getByRole("button", { name: "Save" }).click(); await expect(page.getByText("Your requests")).toBeVisible();

  const review = await as(browser, "review"); await review.goto("/admin/verification"); await review.getByRole("link", { name }).click(); await review.getByRole("button", { name: "Take this one" }).click();
  await review.getByRole("button", { name: "Record a check" }).click(); const d = dialog(review); await d.getByLabel("Kind").selectOption("phone"); await d.getByLabel("What did you check?").fill("Phone number"); await d.getByLabel("How and where?").fill("Called the number on their website");
  await d.getByLabel("Result").selectOption("confirmed"); await d.getByLabel("What did you see?").fill("The owner answered"); await d.getByRole("button", { name: "Save" }).click(); await expect(review.getByText("The owner answered")).toBeVisible();
  await review.getByRole("button", { name: "Decide" }).click(); await d.getByLabel("Decision").selectOption("approved"); await d.getByLabel("Reason", { exact: true }).selectOption("evidence_sufficient"); await d.getByLabel("Message to the organisation").fill("Confirmed by phone"); await d.getByRole("button", { name: "Save" }).click();
  await expect(review.getByText("Approved").first()).toBeVisible(); await page.reload(); await expect(page.getByText("Confirmed by phone").first()).toBeVisible();
});

test("a forgotten password can be changed by email", async ({ page }) => {
  const email = `lost-${unique()}@demo.test`; await page.goto("/sign-up"); await page.getByLabel("Your name").fill("Lost Demo"); await page.getByLabel("Email").fill(email); await page.getByLabel("Password").fill(PASSWORD); await page.getByLabel("I am 18 or older").check(); await page.getByLabel(/I accept the/).check();
  await page.getByRole("main").getByRole("button", { name: "Join free" }).click(); await expect(page.getByText("Check your email")).toBeVisible(); await page.goto(await link(email)); await page.getByRole("button", { name: "Confirm my email" }).click(); await page.waitForURL("**/welcome");
  await page.context().clearCookies(); await page.waitForTimeout(1100); await page.goto("/reset-password"); await page.getByLabel("Email").fill(email); await page.getByRole("button", { name: "Send me a link" }).click(); await expect(page.getByText("Check your email")).toBeVisible();
  await expect.poll(async () => link(email)).toContain("recovery"); await page.goto(await link(email)); await page.getByRole("button", { name: "Choose a new password" }).click(); await page.getByLabel("New password").fill("another-long-password-77"); await page.getByRole("button", { name: "Save new password" }).click(); await page.waitForURL("**/account");
});

test("staff change website wording and a price without code, and both are put back", async ({ browser }) => {
  const admin = await as(browser, "admin"), words = `People first ${unique()}`; expect(code("JBSWY3DPEHPK3PXP")).toMatch(/^\d{6}$/);
  await admin.goto("/admin/plans"); const row = admin.getByRole("row", { name: /^Business Untested/ }), price = async (n: string) => { await row.getByRole("button", { name: "Edit" }).click(); await dialog(admin).getByLabel(/^Price in/).fill(n); await dialog(admin).getByRole("button", { name: "Save" }).click(); await expect(row).toContainText(`R ${n}`); };
  await expect(row).toContainText(/R.399/); await price("401"); await price("399");
  await admin.goto("/admin/site"); const item = admin.getByRole("listitem").filter({ hasText: "Note shown while company details are empty" }).first(); const before = (await item.locator("p").nth(1).textContent())!;
  for (const text of [words, before]) { await item.getByRole("button", { name: "Change" }).click(); await dialog(admin).getByLabel(/Note shown/).fill(text); await dialog(admin).getByRole("button", { name: "Send for review" }).click(); await item.getByRole("button", { name: "Publish" }).click(); await dialog(admin).getByRole("button", { name: "Publish" }).click(); await expect(item.locator("p").nth(1)).toHaveText(text); }
});

test("one person opens a merchant account, posts an offer, and answers the people who write", async ({ page, browser }) => {
  const id = unique(), name = `Demo Thandi Crafts ${id}`, title = `Demo: 200 woven baskets ${id}`; await signIn(page, "youth@demo.test", undefined, PORTAL);
  const org = await start(page, name, "individual", "Producer or grower"); await expect(page.getByRole("heading", { level: 1, name })).toBeVisible(); await expect(page.getByText("Individual").first()).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "Post something" }).first().click(); await page.getByRole("link", { name: "Trade offer" }).click(); await page.waitForURL(`${org}/listings/new?category=trade`);
  await expect(page.getByLabel("This is our own offer")).toBeChecked(); await expect(page.getByLabel("Link to the original notice")).toHaveCount(0);
  await page.getByLabel("Type", { exact: true }).selectOption("supplier_offer"); await page.getByLabel("Title", { exact: true }).fill(title); await page.getByLabel("Description").fill("This is a made-up demo record. Handmade baskets for shops."); await page.getByRole("button", { name: "Send for review" }).click();
  await page.waitForURL(`${org}/listings`); await page.goto("/portal/posts"); const mine = page.getByRole("listitem").filter({ hasText: title }); await expect(mine).toContainText("In review");

  const review = await as(browser, "review"); await review.goto("/admin/opportunities"); await review.getByRole("link", { name: title }).first().click(); await expect(review.getByText("merchant’s own offer")).toBeVisible();
  await review.getByRole("button", { name: "Publish as verified" }).click(); const d = dialog(review); await d.getByLabel("I checked the merchant and the offer").check(); await d.getByLabel("I checked the dates and how to apply").check(); await d.getByLabel("Reason").fill("The offer is real"); await d.getByRole("button", { name: "Save" }).click(); await expect(review.getByText("Published.")).toBeVisible();

  const buyer = await as(browser, "buyer"); await buyer.goto(`/opportunities?q=${encodeURIComponent(title)}`); await buyer.getByRole("link", { name: title }).first().click(); await expect(buyer.getByText("Posted by")).toBeVisible(); await expect(buyer.getByText(name).first()).toBeVisible();
  await buyer.getByRole("button", { name: "Answer this post" }).click(); await dialog(buyer).getByRole("textbox").first().fill("We would like 50 baskets for our shop."); await dialog(buyer).getByRole("button", { name: "Send" }).click(); await expect(buyer.getByText("Your message was sent").or(buyer.getByText(/^Sent\./))).toBeVisible();

  await page.reload(); await expect(mine).toContainText("1 waiting for you"); await mine.getByRole("link", { name: title }).click(); await expect(page.getByText("We would like 50 baskets")).toBeVisible();
  await page.goto(`${org}/listings`); await page.getByRole("button", { name: "Close", exact: true }).click(); await dialog(page).getByRole("button", { name: "Close it" }).click(); await expect(page.getByText("Closed").first()).toBeVisible();
});

test("the website, the admin panel and the merchant portal stay apart", async ({ page, browser }) => {
  await page.goto("/admin/users"); expect(new URL(page.url()).origin).toBe(ADMIN); await expect(page.getByRole("link", { name: "Join free" })).toHaveCount(0);
  await page.goto("/orgs"); expect(new URL(page.url()).origin).toBe(PORTAL);
  await page.goto(`${ADMIN}/opportunities`); expect(new URL(page.url()).origin).toBe(SITE); await page.goto(`${PORTAL}/admin`); expect(new URL(page.url()).origin).toBe(ADMIN);
  for (const at of [ADMIN, PORTAL]) { expect((await page.goto(`${at}/sign-in`))!.headers()["x-robots-tag"]).toContain("noindex"); expect(await (await page.goto(`${at}/robots.txt`))!.text()).toMatch(/Disallow: \/\s/); }
  await page.goto(PORTAL); await expect(page.getByRole("heading", { level: 1, name: "Merchant portal" })).toBeVisible();
  const staff = await as(browser, "admin"); await staff.goto(ADMIN); expect(new URL(staff.url()).pathname).toBe("/admin"); await staff.goto("/account"); await expect(staff.getByLabel("Password")).toBeVisible(); // a staff sign-in does not reach the website
});
