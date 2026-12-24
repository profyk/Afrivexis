import { expect, test, type Page } from "@playwright/test";
import { ADMIN, as, code, country, dialog, emailCode, link, PASSWORD, PORTAL, signIn, SITE, unique } from "./help";

/** The journeys that must always work, done the way a person does them. */
/** Opens a merchant account. The portal first asks about similar names. Gives back the address of the account. */
const KIND: Record<string, RegExp> = { individual: /^Individual/, informal: /^Informal/, registered: /^Registered/, institution: /^Institution/ };
async function start(p: Page, name: string, kind = "registered", category = "Manufacturer") {
  await p.goto("/orgs/new"); await p.getByRole("radio", { name: KIND[kind] }).check(); await p.getByLabel("Name", { exact: true }).fill(name); await p.getByRole("button", { name: "Next" }).click(); await p.getByRole("checkbox", { name: category, exact: true }).check(); await p.getByRole("button", { name: "Next" }).click(); await p.getByRole("button", { name: "Open the account" }).click();
  const done = p.waitForURL(/\/portal\?org=[0-9a-f-]{36}/); await p.getByRole("button", { name: "None of these. Create mine" }).click({ timeout: 2500 }).catch(() => {}); await done; return `${PORTAL}/orgs/${new URL(p.url()).searchParams.get("org")}`;
}
/** Fills in the sign-up form and the code from the email. The country comes first, because its list shows that the page is ready. Without one, the country already chosen stays. */
async function join(p: Page, who: string, to: string, from: string | false = "South Africa") {
  if (from) await country(p.getByLabel("Country"), from); await p.getByLabel("Your name").fill(who); await p.getByLabel("Email").fill(to); await p.getByLabel("Password").fill(PASSWORD);
  await p.getByLabel("I am 18 or older").check(); await p.getByLabel(/I accept the/).check();
  await p.getByRole("main").getByRole("button", { name: /^(Join free|Next: confirm your email)$/ }).click(); await p.getByLabel("Code from the email").fill(await emailCode(to));
}
const day = (n: number) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);
const orgUrl = async (p: Page, name: string) => { await p.goto("/orgs"); return (await p.getByRole("main").getByRole("link", { name }).first().getAttribute("href"))!; };

test("a farmer in Rwanda joins, and buyers there find the business by its flag and town", async ({ page, browser }) => {
  const name = `Demo Kigali Oils ${unique()}`, email = `rwanda-${unique()}@demo.test`;
  await page.goto(`${PORTAL}/sign-up`); const box = page.getByLabel("Country"), choices = page.getByRole("listbox").getByRole("option");
  // The whole list opens with a press, the search knows older names, and leaving with nonsense keeps the last choice.
  await box.click(); await expect(choices.first()).toBeVisible(); expect(await choices.count()).toBe(55 + await page.getByRole("group", { name: "Outside Africa" }).getByRole("option").count());
  await box.fill("swazi"); await expect(choices).toHaveText(["Eswatini"]); await box.fill("xyz"); await expect(page.getByText("No country has this name")).toBeVisible(); await page.getByLabel("Your name").click(); await expect(box).toHaveValue("");
  await box.fill("rwan"); await page.getByRole("option", { name: "Rwanda" }).click(); await expect(box).toHaveValue("Rwanda");
  await join(page, "Keza Demo", email, false); await page.waitForURL(`${PORTAL}/orgs/new**`);
  await expect(page.getByLabel("Country")).toHaveValue("Rwanda"); await expect(page.getByLabel("Province or region")).toBeHidden();
  await country(page.getByLabel("Country"), "South Africa"); await expect(page.getByLabel("Province or region")).toBeVisible(); await country(page.getByLabel("Country"), "Rwanda");
  await page.getByRole("radio", { name: /^Registered business/ }).check(); await page.getByLabel("Name", { exact: true }).fill(name); await page.getByLabel("City or town").fill("Kigali"); await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("What is open in Rwanda")).toBeVisible(); await page.getByRole("checkbox", { name: "Manufacturer", exact: true }).check(); await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("Kigali, Rwanda")).toBeVisible(); const opened = page.waitForURL("**/portal?org=**"); await page.getByRole("button", { name: "Open the account" }).click();
  await page.getByRole("button", { name: "None of these. Create mine" }).click({ timeout: 2500 }).catch(() => {}); await opened;
  const org = new URL(page.url()).searchParams.get("org"); await page.goto(`${PORTAL}/orgs/${org}/company`);
  await page.getByLabel("One clear line").fill("We press avocado oil"); await page.getByLabel("What you do").fill("Avocado oil in bulk and bottles."); await page.getByLabel("Sectors").selectOption({ index: 1 }); await page.getByRole("button", { name: "Save" }).first().click(); await page.getByRole("button", { name: /Publish/ }).first().click();
  const visitor = await (await browser.newContext()).newPage(); await visitor.goto(`${SITE}/companies`); await country(visitor.getByLabel("Works in"), "rwanda"); await visitor.getByRole("button", { name: "Search" }).last().click(); await visitor.waitForURL(/country=RW/);
  const row = visitor.getByRole("listitem").filter({ hasText: name }); await expect(row).toContainText("Kigali, Rwanda"); await expect(row.locator('img[src$="/RW.svg"]')).toBeVisible();
});
test("1, 2, 3 and 10: join, finish a lesson, start a business and invite a colleague with limited access", async ({ page, browser }) => {
  const id = unique(), email = `new-${id}@example.com`, mate = `mate-${id}@example.com`, name = `Nandi Bakery ${id}`;
  await page.goto("/sign-up"); await join(page, "Nandi Demo", email);
  await page.waitForURL("**/welcome"); await page.getByLabel("Entrepreneur").check(); await page.getByRole("button", { name: "Show me what fits" }).click();
  await page.waitForURL("**/welcome?step=app"); await expect(page.getByText("Google Play").first()).toBeVisible(); await page.getByRole("button", { name: "Start my business plan" }).click(); await page.waitForURL("**/impact");

  await page.goto("/learn"); await page.locator("main a[href^='/learn/']").first().click(); await page.getByRole("button", { name: "I finished this lesson" }).click();
  await expect(page.getByText("Your progress is saved")).toBeVisible();

  await signIn(page, email, undefined, PORTAL); const org = await start(page, name);

  await page.goto(`${org}/team`); await page.getByRole("button", { name: "Invite someone" }).click();
  await dialog(page).getByLabel("Email").fill(mate); await dialog(page).getByRole("checkbox", { name: /read/i }).first().check(); await dialog(page).getByRole("button", { name: "Send invitation" }).click();
  await expect(page.getByText(mate)).toBeVisible();

  const other = await (await browser.newContext()).newPage();
  await other.goto("/sign-up"); await join(other, "Mate Demo", mate); await other.waitForURL("**/welcome");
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
  const email = `lost-${unique()}@demo.test`; await page.goto("/sign-up"); await country(page.getByLabel("Country"), "South Africa"); await page.getByLabel("Your name").fill("Lost Demo"); await page.getByLabel("Email").fill(email); await page.getByLabel("Password").fill(PASSWORD); await page.getByLabel("I am 18 or older").check(); await page.getByLabel(/I accept the/).check();
  await page.getByRole("main").getByRole("button", { name: "Join free" }).click(); await page.getByLabel("Code from the email").fill(await emailCode(email)); await page.waitForURL("**/welcome");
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
  const org = await start(page, name, "individual", "Farmer or grower"); await expect(page.getByRole("heading", { level: 1, name })).toBeVisible(); await expect(page.getByText("Individual").first()).toBeVisible();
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
  await page.goto(PORTAL); await expect(page.getByRole("heading", { level: 1, name: "Sell, hire and get found" })).toBeVisible();
  const staff = await as(browser, "admin"); await staff.goto(ADMIN); expect(new URL(staff.url()).pathname).toBe("/admin"); await staff.goto("/account"); await expect(staff.getByLabel("Password")).toBeVisible(); // a staff sign-in does not reach the website
});

test("a merchant adds pictures, a video and a tutorial, and people see them after our team has looked", async ({ page, browser }) => {
  test.setTimeout(150_000); // public pages are kept for up to a minute
  const id = unique(), name = `Demo Teaching Baker ${id}`, title = `Demo: How to bake for a crowd ${id}`; await signIn(page, "youth@demo.test", undefined, PORTAL);
  const org = await start(page, name, "individual", "Farmer or grower"), photo = { name: "photo.png", mimeType: "image/png", buffer: await page.screenshot() };
  const add = async (about: string) => { await page.getByRole("button", { name: "Add a picture" }).first().click(); const d = dialog(page); await d.getByLabel("Picture", { exact: true }).setInputFiles(photo); await d.getByLabel("What does it show?").fill(about); await d.getByLabel("I may use this, and the people in it agree").check(); await d.getByRole("button", { name: "Save" }).click(); await expect(page.getByRole("img", { name: about })).toBeVisible(); };

  await page.goto("/portal/post"); await page.getByRole("link", { name: "Tutorial", exact: true }).click(); await page.waitForURL(/stories\/new\?kind=tutorial/);
  await page.getByLabel("Title", { exact: true }).fill(title); await page.getByLabel("Summary").fill("Plan the dough, the oven and your helpers."); await page.getByLabel("Text").fill("## Start the day before\n\nMade up for a test."); await page.getByRole("button", { name: "Save and go on" }).click(); await page.waitForURL(/stories\/[0-9a-f-]{36}/); const mine = page.url();
  await add("Demo picture of dough"); await page.getByRole("button", { name: "Add a video link" }).click(); const d = dialog(page);
  await d.getByLabel("Link to one YouTube or Vimeo video").fill("https://example.org/film"); await d.getByLabel("What does it show?").fill("Demo film"); await d.getByLabel("I may use this, and the people in it agree").check(); await d.getByRole("button", { name: "Save" }).click(); await expect(d.getByText("Paste the link of one YouTube or Vimeo video.").first()).toBeVisible();
  await d.getByLabel("Link to one YouTube or Vimeo video").fill("https://youtu.be/dQw4w9WgXcQ"); await d.getByRole("button", { name: "Save" }).click(); await expect(page.getByText("Demo film").first()).toBeVisible();
  await page.getByRole("button", { name: "Send for review" }).click(); await expect(page.getByText("Our team is reading this")).toBeVisible(); await expect(page.getByRole("button", { name: "Add a picture" })).toHaveCount(0);
  await page.goto(`${org}/company`); await page.getByLabel("One clear line").fill("Bread for events"); await page.getByLabel("What you do").fill("A made-up demo baker."); await page.getByLabel("Sectors", { exact: false }).first().selectOption({ index: 1 }); await page.getByRole("button", { name: "Save", exact: true }).first().click(); await expect(page.getByText("Saved.").first()).toBeVisible(); await add("Demo picture of the shop"); await page.getByRole("button", { name: "Publish the page" }).click(); await expect(page.getByText("Your page is public.")).toBeVisible(); const shop = (await page.getByRole("link", { name: "See it" }).getAttribute("href"))!;

  const visitor = await (await browser.newContext()).newPage(), review = await as(browser, "review"); await visitor.goto("/news"); await expect(visitor.getByText(title)).toHaveCount(0);
  await review.goto("/admin/stories"); const row = review.getByRole("listitem").filter({ hasText: title }); await row.getByRole("button", { name: "Publish" }).click(); const r = dialog(review);
  await r.getByLabel(/I read the text/).check(); await r.getByLabel(/It teaches or informs/).check(); await r.getByLabel("Reason").fill("Clear and useful"); await r.getByRole("button", { name: "Save" }).click(); await expect(row).toHaveCount(0);
  await review.getByRole("button", { name: /^Pictures and videos/ }).click(); const pic = review.getByRole("listitem").filter({ hasText: name }); await pic.getByRole("button", { name: "Show it" }).click(); await expect(pic).toHaveCount(0);

  await page.goto(mine); const live = (await page.getByRole("link", { name: "See it" }).getAttribute("href"))!, frames: string[] = []; visitor.on("request", (q) => { if (/youtube/.test(q.url())) frames.push(q.url()); });
  await visitor.goto(live); await expect(visitor.getByRole("heading", { level: 1, name: title })).toBeVisible(); await expect(visitor.getByRole("img", { name: "Demo picture of dough" })).toBeVisible(); expect(frames).toEqual([]); // nothing loads from the video's site before a press
  await visitor.getByRole("button", { name: /Play video/ }).click(); await expect(visitor.locator("iframe")).toHaveAttribute("src", /youtube-nocookie\.com\/embed\/dQw4w9WgXcQ/);
  await expect(async () => { await visitor.goto(shop); await expect(visitor.getByRole("img", { name: "Demo picture of the shop" })).toBeVisible({ timeout: 1000 }); }).toPass({ intervals: [5000], timeout: 80_000 }); await visitor.context().addCookies([{ name: "low", value: "1", url: SITE }]); await visitor.reload(); await expect(visitor.getByRole("img", { name: "Demo picture of the shop" })).toHaveCount(0); await visitor.getByRole("button", { name: /Show 1 picture \(/ }).click(); await expect(visitor.getByRole("img", { name: "Demo picture of the shop" })).toBeVisible();
});

test("a video is sent straight to the video service in parts, and a lost part is sent again", async ({ browser }) => {
  // Stands in for the video service, so nothing leaves this computer. The API needs any three MUX_ settings to switch uploads on.
  const page = await as(browser, "owner"), parts: string[] = [], UP = "https://uploads.eu.mux.com/one"; let asked: Record<string, unknown> = {}, lost = false;
  await page.addInitScript(() => { Object.defineProperty(HTMLMediaElement.prototype, "duration", { get: () => 60 }); });
  await page.route(/\/media\/upload$/, (r) => { asked = r.request().postDataJSON() ?? {}; return r.fulfill({ status: 201, json: { id: "00000000-0000-4000-8000-000000000001", url: UP }, headers: { "access-control-allow-origin": PORTAL } }); });
  await page.route(UP, (r) => {
    const headers = { "access-control-allow-origin": "*", "access-control-allow-methods": "PUT", "access-control-allow-headers": "*" }, range = r.request().headers()["content-range"];
    if (r.request().method() === "OPTIONS") return r.fulfill({ status: 200, headers });
    if (parts.length === 1 && !lost) { lost = true; return r.abort(); }
    parts.push(range); return r.fulfill({ status: parts.length === 2 ? 200 : 308, headers });
  });
  const base = await orgUrl(page, "Demo Furniture"); await page.goto(`${base}/company`);
  await page.getByRole("button", { name: "Upload a video" }).click(); const d = dialog(page), size = 10 * 1024 * 1024;
  await d.getByLabel("Video", { exact: true }).setInputFiles({ name: "film.mp4", mimeType: "video/mp4", buffer: Buffer.alloc(size) }); await d.getByLabel("What does it show?").fill("Demo workshop film"); await d.getByLabel("I may use this, and the people in it agree").check(); await d.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("We tell you when it is ready to play")).toBeVisible({ timeout: 20_000 }); expect(asked).toMatchObject({ about: "Demo workshop film", rights: true, place: "company" });
  expect(lost).toBe(true); expect(parts).toEqual([`bytes 0-8388607/${size}`, `bytes 8388608-${size - 1}/${size}`]);
  const free = await as(browser, "buyer"); await free.goto(`${await orgUrl(free, "Demo Coastal")}/company`);
  await expect(free.getByText("Upload your own videos in full HD with a paid plan")).toBeVisible(); await expect(free.getByRole("button", { name: "Add a video link" })).toBeVisible(); await expect(free.getByRole("button", { name: "Upload a video" })).toHaveCount(0);
});

/** Fills a date and time field, some days from now. */
const when = (days: number) => { const d = new Date(Date.now() + days * 864e5); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16); };
test("a job goes from agreed dates to proof, the client confirms it, and the work is shown in public", async ({ page, browser }) => {
  test.setTimeout(150_000);
  const id = unique(), title = `Demo: Shelves for a clinic ${id}`, about = `Demo picture of shelves ${id}`, owner = await as(browser, "owner"), base = await orgUrl(owner, "Demo Furniture"); await signIn(page, "buyer@demo.test", undefined, PORTAL);
  await owner.goto(`${base}/projects/new`); await owner.getByLabel("What is the job?").fill(title); await owner.getByLabel("Is the client on Afrivexis?").fill("Demo Valley"); await owner.getByRole("button", { name: "Choose Demo Valley Growers" }).click(); await owner.getByRole("button", { name: "Record the job" }).click(); await owner.waitForURL(/projects\/[0-9a-f-]{36}/); const job = owner.url();
  await owner.getByRole("button", { name: "Suggest dates" }).click(); const d = dialog(owner); await d.getByLabel(/^Start, date/).fill(when(-1)); await d.getByLabel(/^Finished by/).fill(when(10)); await d.getByRole("button", { name: "Send" }).click(); await expect(d.getByText("Read and accept the job rules first.").first()).toBeVisible(); await d.getByLabel(/I accept the job rules/).check(); await d.getByRole("button", { name: "Send" }).click(); await expect(owner.getByText("Waiting for their answer.")).toBeVisible();

  const theirs = `${await orgUrl(page, "Demo Valley")}/projects`; await page.goto(theirs); await page.getByRole("link", { name: title }).click(); await page.getByRole("button", { name: "Agree", exact: true }).click(); await expect(page.getByText("Planned", { exact: true })).toBeVisible();
  await owner.goto(job); await owner.getByRole("button", { name: "Work has started" }).click(); await d.getByRole("button", { name: "Save" }).click(); await expect(owner.getByText("In progress", { exact: true })).toBeVisible();
  await owner.getByRole("button", { name: "Add a picture" }).click(); await d.getByLabel("Picture", { exact: true }).setInputFiles({ name: "photo.png", mimeType: "image/png", buffer: await owner.screenshot() }); await d.getByLabel("When was it taken?").selectOption("finished"); await d.getByLabel("What does it show?").fill(about); await d.getByLabel("I may use this, and the people in it agree").check(); await d.getByRole("button", { name: "Save" }).click(); await expect(owner.getByRole("img", { name: about })).toBeVisible();
  await owner.getByRole("button", { name: "Send the finished work" }).click(); await expect(d.getByText("1 picture of the finished work added")).toBeVisible(); await d.getByLabel("What did you deliver?").fill("Twelve shelves put up in the clinic store."); await d.getByRole("button", { name: "Send with proof" }).click(); await expect(owner.getByText("Finished, being checked")).toBeVisible();

  await page.reload(); await expect(page.getByRole("img", { name: about })).toBeVisible(); await page.getByRole("button", { name: "Confirm the work is finished" }).click(); await dialog(page).getByRole("button", { name: "Yes, it is finished" }).click(); await expect(page.getByText("Finished and confirmed", { exact: true })).toBeVisible();
  await owner.reload(); await owner.getByRole("link", { name: "Show this work in public" }).click(); await owner.getByLabel("What is it?").selectOption("equipment"); await owner.getByRole("button", { name: "Save and go on" }).click(); await owner.waitForURL(/showcases\/[0-9a-f-]{36}/); const mine = owner.url();
  await owner.getByLabel(about).check(); await owner.getByRole("button", { name: "Use these pictures" }).click(); await expect(owner.getByText("Waiting for our check")).toBeVisible(); await owner.getByRole("button", { name: "Send for review" }).click(); await expect(owner.getByText("Our team is looking at this")).toBeVisible();

  const review = await as(browser, "review"); await review.goto("/admin/showcases"); const row = review.getByRole("listitem").filter({ has: review.getByRole("heading", { name: title }) }); await row.getByRole("button", { name: "Publish" }).click(); const r = dialog(review);
  await r.getByLabel(/I looked at every picture/).check(); await r.getByLabel(/No child, number plate/).check(); await r.getByLabel("Reason").fill("Clear pictures"); await r.getByRole("button", { name: "Save" }).click(); await expect(row).toHaveCount(0);
  await owner.goto(mine); const live = (await owner.getByRole("link", { name: "See it" }).getAttribute("href"))!, visitor = await (await browser.newContext()).newPage(); await visitor.goto(live); await expect(visitor.getByText("The client confirmed on Afrivexis")).toBeVisible(); await expect(visitor.getByRole("img", { name: about })).toBeVisible();
});

test("our team hears a business before it decides about a problem", async ({ page, browser }) => {
  const id = unique(), title = `Demo: Paint a school hall ${id}`, owner = await as(browser, "owner"), base = await orgUrl(owner, "Demo Furniture");
  await owner.goto(`${base}/projects/new`); await owner.getByLabel("What is the job?").fill(title); await owner.getByLabel("Who is the client?").fill("Demo School Board"); await owner.getByRole("button", { name: "Record the job" }).click(); await owner.waitForURL(/projects\/[0-9a-f-]{36}/);
  await owner.getByRole("button", { name: "Set the dates" }).click(); const d = dialog(owner); await d.getByLabel(/^Start, date/).fill(when(1)); await d.getByLabel(/^Finished by/).fill(when(30)); await d.getByLabel(/I accept the job rules/).check(); await d.getByRole("button", { name: "Send" }).click();
  await owner.getByRole("button", { name: "End this job early" }).click(); await d.getByLabel("Why?").fill("The school closed for repairs."); await d.getByRole("button", { name: "Ask to end it" }).click(); await expect(owner.getByText("Our team is looking at it.")).toBeVisible();
  const staff = await as(browser, "admin"); await staff.goto("/admin/projects"); await staff.getByRole("link", { name: new RegExp(title) }).click(); await staff.getByRole("button", { name: "Decide", exact: true }).click(); const s = dialog(staff);
  await s.getByLabel("What happens with the job?").selectOption("end"); await expect(s.getByLabel("Measure").getByRole("option", { name: "Ban from Afrivexis" })).toHaveCount(0); await s.getByLabel("Your decision, in plain words").fill("The school closed, so nobody is to blame."); await s.getByRole("button", { name: "Save the decision" }).click(); await expect(staff.getByText("This case is closed, so the job is private again.")).toBeVisible();
  await owner.reload(); await expect(owner.getByText("This job was closed without a finish")).toBeVisible(); await expect(owner.getByText("It does not count against you.")).toBeVisible(); await page.close();
});

test("a seller from abroad adds a product, staff approve it, and a buyer finds it after the African one and asks", async ({ browser }) => {
  const name = `Demo maize mill ${unique()}`, seller = await as(browser, "seller"), admin = await as(browser, "admin"), buyer = await as(browser, "buyer");
  await seller.goto(`${PORTAL}/orgs`); const base = PORTAL + (await seller.getByRole("main").getByRole("link", { name: "Demo Global Mills" }).getAttribute("href"));
  await seller.goto(`${base}/selling`); await expect(seller.getByText("African buyers can see you")).toBeVisible(); await seller.getByRole("button", { name: "Add a product" }).click(); const f = dialog(seller);
  await f.getByLabel("Product or machine").fill(name); await f.getByLabel("Sector").selectOption({ label: "Agriculture and food" }); await f.getByLabel("What it does, and what comes with it").fill("A made-up mill for this test.");
  await country(f.getByLabel("African countries you deliver to"), "South Africa"); await f.getByLabel("What the price covers").selectOption("CIF"); await f.getByLabel("Price from").fill("3900"); await f.getByRole("button", { name: "Save" }).click();
  await expect(f.getByText("Confirm that the product is real").first()).toBeVisible(); await f.getByLabel("This product is real, ours to sell and legal to export").check(); await f.getByRole("button", { name: "Save" }).click(); await expect(seller.getByText(name).first()).toBeVisible();
  const mine = buyer; await mine.goto(`/products?q=${encodeURIComponent(name)}`); await expect(mine.getByRole("link", { name })).toHaveCount(0);

  await admin.goto(`${ADMIN}/admin/products`); const card = admin.getByRole("listitem").filter({ has: admin.getByRole("heading", { name }) }); await card.getByRole("button", { name: "Approve" }).click(); const d = dialog(admin);
  await d.getByLabel("I read everything and looked at every picture").check(); await d.getByLabel(/It may be sold/).check(); await d.getByLabel("Reason").fill("A real product in this test"); await d.getByRole("button", { name: "Save" }).click(); await expect(card).toHaveCount(0);

  const heads = mine.getByRole("heading", { level: 2 }).filter({ hasText: /^From/ }); await expect(async () => { await mine.goto("/products?q=maize+mill"); await expect(heads).toHaveText(["From African suppliers", "From international sellers"], { timeout: 1000 }); await expect(mine.getByRole("link", { name })).toBeVisible({ timeout: 1000 }); }).toPass({ timeout: 90_000, intervals: [5000] }); // public pages may be a minute old
  await mine.getByRole("link", { name }).click(); await expect(mine.getByRole("heading", { name: "Before you buy from abroad" })).toBeVisible(); await expect(mine.getByRole("heading", { name: "African suppliers of something similar" })).toBeVisible();
  await mine.getByRole("button", { name: "Ask the seller" }).click(); await expect(dialog(mine).getByLabel("Your question")).toHaveValue(new RegExp(name)); await dialog(mine).getByRole("button", { name: "Send request" }).click();
  await seller.goto(`${base}/connections`); await expect(seller.getByText(`We are interested in: ${name}`)).toBeVisible();
});

test("a buyer sees which African agreement may help, and staff keep the rules current", async ({ page, browser }) => {
  await page.goto("/trade"); await country(page.getByLabel("The goods are made in"), "South Africa"); await country(page.getByLabel("They go to"), "Kenya"); await page.getByRole("button", { name: "Check" }).click();
  await expect(page.getByRole("heading", { name: "From South Africa to Kenya" })).toBeVisible(); await expect(page.getByText("Register with SARS before your first AfCFTA shipment").first()).toBeVisible();
  await page.goto("/products?q=maize"); await page.getByRole("link", { name: "Demo maize mill, 500 kg an hour" }).click();
  await expect(page.getByRole("heading", { name: "Southern African Customs Union" })).toBeVisible(); await expect(page.getByText(/says it can give a SADC certificate of origin/)).toBeVisible(); await expect(page.getByText("We found no agreement in use for Angola")).toBeVisible();
  await page.goto("/products?q=maize"); await page.getByRole("link", { name: "Demo maize mill, 2 tonnes an hour" }).click(); await expect(page.getByText("African agreements do not lower the duty on this")).toBeVisible();
  const staff = await as(browser, "admin"); await staff.goto("/admin/trade"); await staff.getByRole("region", { name: "Countries in SADC Free Trade Area" }).getByRole("row", { name: /Comoros/ }).getByRole("button", { name: "Change" }).click();
  const box = staff.getByRole("dialog", { name: "Comoros, SADC Free Trade Area" }); await box.getByLabel("Check again on").fill(new Date(Date.now() + 60 * 864e5).toISOString().slice(0, 10)); await box.getByLabel("What you checked").fill("Compared with the SADC list"); await box.getByRole("button", { name: "Save" }).click();
  await expect(box).toBeHidden(); await expect(staff.getByRole("row", { name: /Comoros/ })).toContainText("again by");
});

test("a password can be shown and hidden at every address", async ({ page }) => {
  for (const at of [SITE, ADMIN, PORTAL]) {
    await page.goto(`${at}/sign-in`); const box = page.getByLabel("Password"); await box.fill("four random words");
    await expect(box).toHaveAttribute("type", "password"); await page.getByRole("button", { name: "Show password" }).click(); await expect(box).toHaveAttribute("type", "text"); await expect(box).toHaveValue("four random words");
    await page.getByRole("button", { name: "Hide password" }).click(); await expect(box).toHaveAttribute("type", "password");
  }
  await page.goto(`${ADMIN}/sign-in`); await expect(page.getByRole("link", { name: "Join free" })).toHaveCount(0); await expect(page.getByText("By invitation only")).toBeVisible();
  await page.goto(PORTAL); await page.getByRole("main").getByRole("link", { name: "Transport" }).click(); await page.waitForURL(/\/sign-up\?next=.*transport/);
});

test("a merchant joins in the portal with a code, and can stop and go on later", async ({ page }) => {
  const id = unique(), email = `merchant-${id}@example.com`;
  await page.goto(`${SITE}/`); await page.getByRole("link", { name: "Join as an investor" }).click(); await page.waitForURL(`${PORTAL}/sign-up?**`);
  await country(page.getByLabel("Country"), "South Africa"); await page.getByLabel("Your name").fill("Demo Merchant"); await page.getByLabel("Email").fill(email); await page.getByLabel("Password").fill(PASSWORD); await page.getByLabel("I am 18 or older").check(); await page.getByLabel(/I accept the/).check();
  await page.getByRole("button", { name: "Next: confirm your email" }).click();
  const box = page.getByLabel("Code from the email"), good = await emailCode(email);
  await box.fill(good === "111111" ? "222222" : "111111"); await expect(page.getByText("That code is not right")).toBeVisible();
  // Leaving before the code is typed: signing in asks for it again. A new one is sent at most every 30 seconds, so the first still works.
  await page.goto(`${PORTAL}/sign-in?next=/orgs/new`); await page.getByLabel("Email").fill(email); await page.getByLabel("Password").fill(PASSWORD); await page.getByRole("main").getByRole("button", { name: "Sign in" }).click();
  await box.waitFor(); await box.fill(await emailCode(email)); await page.waitForURL(`${PORTAL}/orgs/new**`);
  await page.getByRole("radio", { name: /^Individual/ }).check(); await page.getByLabel("Name", { exact: true }).fill(`Demo Capital ${id}`); await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("checkbox", { name: "Investor", exact: true }).check(); await page.reload(); await expect(page.getByText("Welcome back")).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Investor", exact: true })).toBeChecked(); await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText(`Demo Capital ${id}`)).toBeVisible(); await page.getByRole("button", { name: "Open the account" }).click(); await page.waitForURL(/\/portal\?org=/);
});

test("Google and Apple show only when they are switched on, and never for staff", async ({ page }) => {
  await page.goto(`${SITE}/sign-in`); await expect(page.getByLabel("Password")).toBeVisible(); await expect(page.getByRole("button", { name: /Continue with/ })).toHaveCount(0);
  await page.route("**/auth/v1/settings", (r) => r.fulfill({ json: { external: { google: true, apple: true, email: true } }, headers: { "access-control-allow-origin": "*" } }));
  await page.route("**/auth/v1/authorize**", (r) => r.fulfill({ contentType: "text/html", body: "Provider" }));
  for (const at of [SITE, PORTAL]) for (const path of ["/sign-in", "/sign-up"]) for (const who of ["Google", "Apple"]) {
    await page.goto(at + path); await page.getByRole("button", { name: `Continue with ${who}` }).click(); await page.waitForURL("**/auth/v1/authorize**");
    const to = new URL(page.url()).searchParams; expect(to.get("provider")).toBe(who.toLowerCase()); expect(to.get("redirect_to")).toBe(`${at}/auth/callback`);
  }
  await page.goto(`${ADMIN}/sign-in`); await expect(page.getByLabel("Password")).toBeVisible(); await expect(page.getByRole("button", { name: /Continue with/ })).toHaveCount(0);
  await page.goto(`${SITE}/auth/callback?error=access_denied`); await expect(page.getByText("You are not signed in yet")).toBeVisible();
});

test("a truck company advertises a route across a border, staff confirm the permit, and a visitor finds it with the law behind it", async ({ browser, page }) => {
  const town = `Francistown ${unique()}`, title = `Demo steel to ${town}`, carrier = await as(browser, "buyer"), staff = await as(browser, "review");
  await carrier.goto(`${PORTAL}/orgs`); const base = PORTAL + (await carrier.getByRole("main").getByRole("link", { name: "Demo Coastal Freight" }).getAttribute("href"));
  await carrier.goto(`${base}/transport`); await carrier.getByRole("button", { name: "Add a service" }).click(); const f = dialog(carrier);
  await f.getByLabel("Kind of service").selectOption("road"); await f.getByLabel("Title").fill(title); await f.getByLabel("What you offer").fill("Steel beams on flatbed trailers, every second week."); await f.getByLabel("From", { exact: true }).fill("Durban"); await f.getByLabel("To", { exact: true }).fill(town); await country(f.getByLabel("Country it ends in"), "Botswana");
  await f.getByLabel("How often").selectOption("on_request"); await f.getByLabel("Very large or heavy loads").check(); await f.getByLabel("Who does the work?").selectOption("own"); await f.getByRole("button", { name: "Save" }).click();
  await expect(f.getByText("Agree to the rules for carriers").first()).toBeVisible(); await f.getByLabel("We follow the rules for transport companies").check(); await f.getByRole("button", { name: "Save" }).click();
  const row = carrier.getByRole("listitem").filter({ hasText: title }); await expect(row.getByText("Papers needed")).toBeVisible(); await expect(row.getByText("Still needed: Cross-border permit, Licence to carry goods under customs control.")).toBeVisible();
  const paper = carrier.getByRole("listitem").filter({ hasText: "Cross-border permit" }).filter({ hasText: "Why we ask" }), number = `CB-${unique()}`; await paper.getByRole("button").first().click();
  await f.getByLabel("Your answer").fill(`Permit for Botswana, for all five trucks. Reference ${number}.`); await f.getByLabel("Number on the paper").fill(number); await f.getByRole("button", { name: "Send for checking" }).click(); await expect(f).toHaveCount(0);
  await staff.goto(`${ADMIN}/admin/transport`); const card = staff.getByRole("listitem").filter({ hasText: number }).filter({ has: staff.getByRole("heading", { level: 2 }) }); await card.getByRole("button", { name: "Confirm" }).click(); const d = dialog(staff);
  await d.getByLabel("Where did you confirm it?").fill("Made-up check in this test"); await d.getByLabel("Confirmed until").fill(new Date(Date.now() + 90 * 864e5).toISOString().slice(0, 10)); await d.getByLabel("Reason").fill("The permit covers Botswana"); await d.getByRole("button", { name: "Save" }).click(); await expect(card).toHaveCount(0);
  const bond = carrier.getByRole("listitem").filter({ hasText: "Licence to carry goods under customs control" }).filter({ hasText: "Why we ask" }), answer = `Customs releases every load first. Reference ${unique()}.`; await bond.getByRole("button").first().click();
  await f.getByLabel("This does not apply to us").check(); await f.getByLabel("Your answer").fill(answer); await f.getByRole("button", { name: "Send for checking" }).click(); await expect(f).toHaveCount(0);
  await staff.reload(); const second = staff.getByRole("listitem").filter({ hasText: answer }).filter({ has: staff.getByRole("heading", { level: 2 }) }); await second.getByRole("button", { name: "Confirm" }).click();
  await d.getByLabel("Where did you confirm it?").fill("Made-up check in this test"); await d.getByLabel("Confirmed until").fill(new Date(Date.now() + 90 * 864e5).toISOString().slice(0, 10)); await d.getByLabel("Reason").fill("Goods are released before loading"); await d.getByRole("button", { name: "Save" }).click(); await expect(second).toHaveCount(0);
  await carrier.reload(); await expect(row.getByText("Public", { exact: true })).toBeVisible();
  await page.goto("/transport"); await page.getByLabel("From", { exact: true }).fill("durban"); await page.getByLabel("To", { exact: true }).fill(town.toLowerCase()); await page.getByRole("button", { name: "Show results" }).click(); await page.getByRole("link", { name: title }).click();
  await expect(page.getByText("Cross-Border Road Transport Act 4 of 1998")).toBeVisible(); await expect(page.getByText("It does not mean that a union supports a company")).toBeVisible(); await expect(page.getByText(number)).toHaveCount(0); await expect(page.getByRole("link", { name: "Sign in to ask the company" })).toBeVisible();
});

test("an air cargo company adds a flight to China, and the form asks only what fits the kind of work", async ({ browser, page }) => {
  const to = `Guangzhou ${unique()}`, title = `Demo parts to ${to}`, air = await as(browser, "buyer");
  await air.goto(`${PORTAL}/orgs`); const base = PORTAL + (await air.getByRole("main").getByRole("link", { name: "Demo Highveld Air Cargo" }).getAttribute("href"));
  await air.goto(`${base}/transport`); await air.getByRole("button", { name: "Add a service" }).click(); const f = dialog(air), kind = f.getByLabel("Kind of service");
  await kind.selectOption("clearing"); await expect(f.getByLabel("Where you work")).toBeVisible(); await expect(f.getByLabel("How often")).toHaveCount(0); await expect(f.getByLabel("We take dangerous goods")).toHaveCount(0);
  await kind.selectOption("sea"); await expect(f.getByLabel("People, by charter flight")).toHaveCount(0);
  await kind.selectOption("air"); await f.getByLabel("Title").fill(title); await f.getByLabel("What you offer").fill("Machine parts and samples, twice a month."); await f.getByLabel("From", { exact: true }).fill("Johannesburg"); await f.getByLabel("To", { exact: true }).fill(to); await country(f.getByLabel("Country it ends in"), "China");
  await f.getByLabel("How often").selectOption("weekly"); await f.getByLabel("General goods").check(); await f.getByLabel("Who does the work?").selectOption("own"); await f.getByLabel("We follow the rules for transport companies").check(); await f.getByRole("button", { name: "Save" }).click();
  await expect(f).toHaveCount(0); await expect(air.getByRole("listitem").filter({ hasText: title }).getByText("Public", { exact: true })).toBeVisible();  // its papers for flights abroad are confirmed already
  await page.goto("/transport"); await page.getByRole("navigation", { name: "Kinds of transport" }).getByRole("link", { name: "Airlines and air charter" }).click(); await page.waitForURL(/mode=air/);
  await page.getByLabel("To", { exact: true }).fill(to.toLowerCase()); await page.getByRole("button", { name: "Show results" }).click(); await page.getByRole("link", { name: title }).click();
  await expect(page.getByText("International Air Services Act 60 of 1993")).toBeVisible(); await expect(page.getByText("People pretend to be customs officials")).toBeVisible();
  await page.goto("/transport/rules"); await page.getByRole("navigation", { name: "Kinds of transport" }).getByRole("link", { name: "Shipping lines" }).click(); await expect(page.locator("#for-sea").getByText("Agreements with seafarers")).toBeInViewport();
});

test("a visitor finds a gap and works out the numbers, a member keeps it as an idea, and staff check a figure again", async ({ browser, page }) => {
  await page.goto("/"); await expect(page.getByRole("heading", { name: "If you consume it, produce it." })).toBeVisible(); await page.getByRole("link", { name: "See the gaps to fill" }).click();
  await page.getByRole("link", { name: "Make the clothes we wear" }).click(); await expect(page.getByRole("heading", { name: "The gap in figures" })).toBeVisible(); await expect(page.getByText("not a promise that you will earn")).toBeVisible();
  await page.getByLabel("What one customer pays").fill("140"); await page.getByLabel("What it costs you to make or buy one").fill("90"); await page.getByLabel("Costs every month, even with no sales").fill("3000"); await page.getByLabel("What you need to live on each month").fill("4000"); await expect(page.getByText("140 sales a month")).toBeVisible();
  await page.getByLabel("What one customer pays").fill("80"); await expect(page.getByText(/sales a month/)).toHaveCount(0);
  const member = await as(browser, "buyer"); await member.goto("/gaps/clothing"); await member.getByRole("button", { name: "Keep this as my idea" }).click(); await member.waitForURL("**/impact/ideas"); await expect(member.getByRole("main").getByText("Make the clothes we wear").first()).toBeVisible();
  const staff = await as(browser, "admin"); await staff.goto(`${ADMIN}/admin/gaps`); await staff.getByRole("link", { name: "Spin and weave our own wool" }).click();
  await staff.getByRole("listitem").filter({ hasText: "Raw wool sold to other countries" }).getByRole("button", { name: "Check or change" }).click(); const d = dialog(staff), again = new Date(Date.now() + 200 * 864e5).toISOString().slice(0, 10);
  await d.getByLabel("Check again on").fill(again); await d.getByLabel("What you checked").fill("Compared with the official record in this test"); await d.getByRole("button", { name: "Save" }).click(); await expect(d).toHaveCount(0);
  await staff.reload(); await expect(staff.getByRole("listitem").filter({ hasText: "Raw wool sold to other countries" })).toContainText(String(new Date(again).getFullYear()));
});

test("a farmer sells spinach at once and cattle after the mark is confirmed, a buyer finds both, and one tap takes the spinach down", async ({ browser, page }) => {
  const id = unique(), town = `Letsitele ${id}`, crop = `Demo baby spinach ${id}`, herd = `Demo Nguni cows ${id}`, name = `Demo Hill Farm ${id}`, farmer = await as(browser, "owner"), staff = await as(browser, "review"); farmer.setViewportSize({ width: 390, height: 844 });
  await farmer.goto(`${PORTAL}/portal`); const base = await start(farmer, name, "individual", "Farmer or grower"), f = dialog(farmer);
  const add = async (kind: string, what: string, much: string, unit: string) => {
    await farmer.getByRole("button", { name: "Add a harvest" }).click(); await f.getByLabel("What do you sell?").selectOption(kind); await f.getByLabel("Name", { exact: true }).fill(what); await f.getByLabel("How much", { exact: true }).fill(much); await f.getByLabel("Counted in").selectOption(unit);
    await f.getByLabel("How often").selectOption(kind === "livestock" ? "once" : "weekly"); await f.getByLabel("Last day").fill(day(40)); await f.getByLabel("Nearest town").fill(town); await f.getByLabel("Who moves it?").selectOption("collect");
  };
  await farmer.goto(`${base}/farming`); await farmer.getByRole("button", { name: "Show my farm" }).click(); await f.getByLabel("Your farm in one line").fill("Made-up greens for this test"); await f.getByLabel("About you and your farm").fill("This is a made-up demo record."); await f.getByRole("button", { name: "Show it to buyers" }).click(); await expect(farmer.getByText("Your page is public.")).toBeVisible();
  await add("vegetables", crop, "250", "bunch"); await f.getByLabel("Anything else buyers should know").fill("Organic, cut in the morning."); await f.getByRole("button", { name: "Save" }).click();
  await expect(f.getByText("Name the system that stands behind this claim").first()).toBeVisible(); await f.getByLabel("Anything else buyers should know").fill("Cut in the morning."); await f.getByLabel("This is ours to sell").check(); await f.getByRole("button", { name: "Save" }).click(); await expect(f).toHaveCount(0);
  const green = farmer.getByRole("listitem").filter({ hasText: crop }), cows = farmer.getByRole("listitem").filter({ hasText: herd }); await expect(green.getByText("Public", { exact: true })).toBeVisible();
  await add("livestock", herd, "6", "head"); await f.getByLabel("The animals are healthy and free to move").check(); await f.getByLabel("This is ours to sell").check(); await f.getByRole("button", { name: "Save" }).click(); await expect(cows.getByText("Still needed: Registered animal mark.")).toBeVisible();
  const number = `MARK-${id}`; await farmer.getByRole("listitem").filter({ hasText: "Registered animal mark" }).filter({ hasText: "Why we ask" }).getByRole("button").first().click(); await f.getByLabel("Your answer").fill("Our mark, in my own name."); await f.getByLabel("Number on the paper").fill(number); await f.getByRole("button", { name: "Send for checking" }).click(); await expect(f).toHaveCount(0);
  await staff.goto(`${ADMIN}/admin/farming`); const card = staff.getByRole("listitem").filter({ hasText: number }).filter({ has: staff.getByRole("heading", { level: 2 }) }); await card.getByRole("button", { name: "Confirm" }).click(); const d = dialog(staff);
  await d.getByLabel("Where did you confirm it?").fill("Made-up check in this test"); await d.getByLabel("Confirmed until").fill(day(90)); await d.getByLabel("Reason").fill("The mark is in the name of the farm"); await d.getByRole("button", { name: "Save" }).click(); await expect(card).toHaveCount(0);
  await page.goto("/farmers"); await page.getByLabel("Near town").fill(town.toLowerCase()); await page.getByLabel("I need it on").fill(day(7)); await page.getByRole("button", { name: "Show results" }).click(); await expect(page.getByRole("link", { name: herd })).toBeVisible(); await page.getByRole("link", { name: crop }).click();
  await expect(page.getByText("250 bunches every week").first()).toBeVisible(); await expect(page.getByRole("link", { name: `Find a truck from ${town}` })).toBeVisible(); await expect(page.getByRole("link", { name: "Sign in to ask the farmer" })).toBeVisible();
  await farmer.reload(); await green.getByRole("button", { name: /Sold out/ }).click(); await expect(green.getByText("Sold out", { exact: true }).first()).toBeVisible(); await expect(green.getByText("Public", { exact: true })).toHaveCount(0); 
  // The website keeps a page for up to a minute, so this asks the backend.
  expect((await page.request.get(`${process.env.E2E_API_URL ?? "http://localhost:8000"}/api/v1/farming/${new URL(page.url()).pathname.split("/").pop()}`)).status()).toBe(404);
});

test("a visitor finds an industry and what it needs, and staff look at a health offer first", async ({ page, browser }) => {
  await page.goto("/sectors"); await page.getByRole("link", { name: "Aviation and air cargo" }).click(); await expect(page.getByRole("heading", { level: 1, name: "Aviation and air cargo" })).toBeVisible(); await expect(page.getByRole("heading", { name: "What the law asks" })).toBeVisible(); await expect(page.getByText(/^Source:/).first()).toBeVisible();
  await page.getByRole("link", { name: "Find air cargo and charter flights" }).click(); await expect(page).toHaveURL(/\/transport\?mode=air/); await expect(page.getByRole("heading", { level: 1, name: "Find transport" })).toBeVisible();
  await page.goto("/sectors/water"); await page.getByRole("link", { name: "Electricity and energy" }).first().click(); await expect(page.getByRole("heading", { name: "Who needs this industry" })).toBeVisible();
  await page.goto("/sectors/health"); await expect(page.getByText("Medicine is never sold on Afrivexis").first()).toBeVisible(); await expect(page.getByText("Demo clinic bed")).toBeVisible(); await expect(page.getByText("Demo examination trolley")).toHaveCount(0);
  const review = await as(browser, "review"); await review.goto("/admin/products"); await review.getByRole("button", { name: "African companies" }).click(); const row = review.getByRole("listitem").filter({ hasText: "Demo examination trolley" }); await expect(row.getByText("What to look for")).toBeVisible(); await expect(row.getByRole("link", { name: "SAHPRA list of licensed establishments" })).toBeVisible();
  const admin = await as(browser, "admin"), title = `Demo fact ${unique()}`; await admin.goto("/admin/industry-facts"); await admin.getByRole("button", { name: "Add a fact" }).click(); const d = dialog(admin);
  await d.getByLabel("Industry").selectOption({ label: "Forestry and timber" }); await d.getByLabel("Title").fill(title); await d.getByLabel("In plain words").fill("Made up for a test, and hidden from the public."); await d.getByLabel("Who says so").fill("Demo office"); await d.getByLabel("Show it").uncheck(); await d.getByLabel("Official page").fill("https://example.org/rule"); await d.getByLabel("Check again on").fill(day(90)); await d.getByLabel("What you checked").fill("Read for a test"); await d.getByRole("button", { name: "Save" }).click();
  await admin.getByRole("button", { name: "What the law asks" }).click(); await expect(admin.getByRole("listitem").filter({ hasText: title })).toContainText("Hidden");
});

test("someone lays a brick, comes back later and finds the wall", async ({ page }) => {
  await page.clock.setFixedTime(new Date("2027-01-04T10:00:00")); await page.goto("/future");
  await expect(page.getByRole("img", { name: "A castle of 365 bricks. None are laid yet." })).toBeVisible();
  await page.getByLabel("What is your brick?").fill("Read two pages"); await page.getByRole("button", { name: "Start my wall" }).click();
  await page.getByRole("button", { name: "Lay today’s brick" }).click(); await expect(page.getByText("1 brick laid. 364 to go.")).toBeVisible(); await expect(page.getByRole("button", { name: "Lay today’s brick" })).toHaveCount(0);
  await page.clock.setFixedTime(new Date("2027-01-08T10:00:00")); await page.reload(); await expect(page.getByText("A missed day doesn’t break a wall.")).toBeVisible();
  await page.getByRole("button", { name: "Lay today’s brick" }).click(); await expect(page.getByText("2 bricks laid. 363 to go.")).toBeVisible();
  await expect(page.locator("#support ~ div a[href='tel:0800567567']")).toBeVisible(); await page.getByRole("link", { name: "What helps on a hard day" }).click(); await expect(page.locator("a[href='tel:0800567567']")).toBeVisible();
});

test("a mining company cannot offer gold, staff read its ore advert first, and a visitor then finds it with checks to do before paying", async ({ browser, page }) => {
  const title = `Demo manganese ${unique()}`, miner = await as(browser, "buyer"), staff = await as(browser, "review");
  await miner.goto(`${PORTAL}/orgs`); const base = PORTAL + (await miner.getByRole("main").getByRole("link", { name: "Demo Ridge Minerals" }).getAttribute("href"));
  await miner.goto(`${base}/extractives`); await miner.getByRole("button", { name: "Add an advert" }).click(); const f = dialog(miner);
  await f.getByLabel("What do you do?").selectOption("traded_minerals"); await f.getByLabel("Manganese").check(); await f.getByLabel("Title").fill("Gold bars, 22 carat"); await f.getByLabel("Describe it").fill("Lumpy ore from one mine, loaded on your truck."); await f.getByLabel("Town or mine").fill("Hotazel"); await f.getByLabel("How does the buyer get it?").selectOption("collect");
  await f.getByLabel("We follow the rules for this work").check(); await f.getByRole("button", { name: "Save" }).click(); await expect(f.getByText("Nobody may offer or ask for gold or platinum").first()).toBeVisible();
  await f.getByLabel("Title").fill(title); await f.getByRole("button", { name: "Save" }).click(); await expect(f).toHaveCount(0);
  const row = miner.getByRole("listitem").filter({ hasText: title }); await expect(row.getByText("In review")).toBeVisible();
  // The website keeps a page for up to a minute, so this asks the backend.
  const found = async () => (await (await page.request.get(`${process.env.E2E_API_URL ?? "http://localhost:8000"}/api/v1/extractives?q=${encodeURIComponent(title)}`)).json()).total; expect(await found()).toBe(0);
  await staff.goto(`${ADMIN}/admin/extractives`); await staff.getByRole("button", { name: "Adverts" }).or(staff.getByRole("tab", { name: "Adverts" })).click(); const card = staff.getByRole("listitem").filter({ has: staff.getByRole("heading", { name: title }) }); await card.getByRole("button", { name: "Approve" }).click(); const d = dialog(staff);
  await d.getByLabel("Reason").fill("It fits the paper about the source"); await d.getByRole("button", { name: "Save" }).click(); await expect(card).toHaveCount(0);
  await miner.reload(); await expect(row.getByText("Public", { exact: true })).toBeVisible();
  await page.goto(`/mining-oil-gas?q=${encodeURIComponent(title)}`); await page.getByRole("link", { name: title }).click(); await expect(page.getByRole("heading", { name: "Before you pay" })).toBeVisible(); await expect(page.getByText("DEMO-0000")).toHaveCount(0); await expect(page.getByText("never holds money")).toBeVisible();
});

test("a finder looks up a stone, dates a report with a photo, gets an answer and is named, and anybody can check the proof", async ({ browser, page }) => {
  const id = unique(), title = `Demo green stones ${id}`, place = `Made-up farm ${id}`, finder = await as(browser, "owner"), staff = await as(browser, "review"), f = dialog(finder), d = dialog(staff); finder.setViewportSize({ width: 390, height: 844 });
  await page.goto("/minerals"); await country(page.getByLabel("Country"), "Tanzania"); await page.getByLabel("Name, colour or use").fill("blue"); await page.getByRole("button", { name: "Show results" }).click(); await page.getByRole("link", { name: "Tanzanite" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Tanzanite"); await expect(page.getByText("Merelani").first()).toBeVisible(); await page.getByRole("link", { name: "Read what to do, step by step" }).click(); await expect(page.getByText("Rough diamond: hand it in at the police station")).toBeVisible();

  await finder.goto("/credit"); await finder.getByRole("link", { name: "Write my report" }).click(); await finder.getByRole("radio", { name: "I found a mineral or a stone" }).check(); await finder.getByLabel("Give it a short name").fill(title); await finder.getByLabel("What do you think it is?").selectOption("emerald");
  await finder.getByLabel("Tell us in your own words").fill("After the rain I saw green stones in the river bank. I left them there."); await finder.getByLabel("Who else had a part in it?").fill("My sister"); await finder.getByLabel("Exact place", { exact: false }).first().fill(place); await finder.getByRole("button", { name: "Save and go on" }).click();
  await finder.waitForURL(/\/credit\/mine\/[0-9a-f-]{36}/); const url = finder.url(); await expect(finder.getByText("Only you can see this.")).toBeVisible();
  await finder.getByRole("button", { name: "Add a photo" }).click(); await f.getByLabel("What does it show?").fill("The stones beside a coin"); await f.getByLabel("Photo", { exact: true }).setInputFiles("../packages/ui/public/minerals/emerald.webp"); await f.getByRole("button", { name: "Add" }).click(); await expect(finder.getByRole("button", { name: "Open The stones beside a coin" })).toBeVisible();
  await finder.getByLabel("My words are true").check(); await finder.getByLabel("I know that this proves a date").check(); await finder.getByRole("button", { name: "Send my report" }).click(); await expect(finder.getByRole("heading", { name: "Your dated proof" })).toBeVisible();
  const ref = /AFX-\w{4}-\w{4}/.exec(await finder.getByRole("main").innerText())![0], digest = (await finder.locator("code").first().innerText()).trim();

  await staff.goto(`${ADMIN}/admin/credit`); await expect(staff.getByText(title)).toHaveCount(0); await staff.getByRole("link", { name: `Open ${ref}` }).click(); await expect(staff.getByRole("heading", { name: title })).toBeVisible(); await expect(staff.getByText("Kept private by the person")).toBeVisible(); await expect(staff.getByText(place)).toHaveCount(0);
  await staff.getByRole("button", { name: "Answer", exact: true }).click(); await d.getByLabel("Your answer").fill("Thank you. The Council for Geoscience can tell you what it is."); await d.getByRole("button", { name: "Send the answer" }).click(); await expect(d).toHaveCount(0);
  await finder.reload(); await expect(finder.getByText("The Council for Geoscience can tell you what it is.").first()).toBeVisible(); await expect(finder.getByText("Our team opened it on")).toBeVisible();
  await finder.getByRole("button", { name: "Ask for public credit" }).click(); await f.getByLabel("The name people will read").fill(`Demo Finder ${id}`); await f.getByLabel("The story everybody may read").fill("Made-up story for this test. Two sisters saw green stones after the rain."); await f.getByLabel("Everybody I name").check(); await f.getByLabel("I know that everybody").check(); await f.getByRole("button", { name: "Send to our team" }).click(); await expect(f).toHaveCount(0);
  await staff.reload(); await staff.getByRole("button", { name: "Show it" }).click(); await d.getByLabel("What did you check?").fill("Made-up check in this test."); await d.getByLabel("Reason").fill("The photo fits the words"); await d.getByRole("button", { name: "Save" }).click(); await expect(d).toHaveCount(0);
  await finder.reload(); await finder.getByRole("link", { name: "See the page" }).click(); await expect(finder.getByText(`Demo Finder ${id}`).first()).toBeVisible(); await expect(finder.getByText(place)).toHaveCount(0);
  await page.goto(`/credit/check?ref=${ref}&digest=${digest}`); await expect(page.getByText("They belong together", { exact: true })).toBeVisible(); await expect(page.getByText(title)).toHaveCount(0);
  await page.getByLabel("Fingerprint").fill("0".repeat(64)); await page.getByRole("button", { name: "Check" }).click(); await expect(page.getByText("They do not belong together", { exact: true })).toBeVisible();
  await finder.goto(url); await finder.getByRole("button", { name: "Take it down" }).click(); await f.getByRole("button", { name: "Take it down" }).click(); await expect(finder.getByText("Taken down by you")).toBeVisible();  // no made-up person stays on the public page
});
