import { expect, test } from "@playwright/test";
import { as, country, dialog, PORTAL, unique } from "./help";

/** The promise of Afrivexis in one journey: two businesses in two countries that never heard of each other start to talk. The match worker has to run. */
test("a farmer in Nigeria and a fertiliser maker in South Africa find each other and start to talk", async ({ browser }) => {
  test.setTimeout(120_000);
  const id = unique(), farmName = `Demo Kano Farm ${id}`, offer = `Demo NPK fertiliser ${id}`, need = `Fertiliser for maize ${id}`, farmer = await as(browser, "buyer"), maker = await as(browser, "owner");
  await maker.goto(`${PORTAL}/orgs`); const works = PORTAL + (await maker.getByRole("main").getByRole("link", { name: "Demo Furniture Works" }).getAttribute("href")), m = dialog(maker), f = dialog(farmer);
  await maker.goto(`${works}/company`); await maker.locator("section").filter({ has: maker.getByRole("heading", { name: "Products and services" }) }).getByRole("button", { name: "Add", exact: true }).click();
  await m.getByLabel("Name", { exact: true }).fill(offer); await m.getByLabel("Smallest order").fill("10 tonnes"); await country(m.getByLabel("Countries you deliver to"), "Nigeria"); await m.getByLabel("Days until you can deliver").fill("21"); await m.getByLabel("Show on our page").check(); await m.getByRole("button", { name: "Save" }).click(); await expect(m).toHaveCount(0);

  await farmer.goto(`${PORTAL}/orgs/new`); await country(farmer.getByLabel("Country"), "Nigeria"); await farmer.getByRole("radio", { name: /^Informal/ }).check(); await farmer.getByLabel("Name", { exact: true }).fill(farmName); await farmer.getByRole("button", { name: "Next" }).click();
  await farmer.getByRole("checkbox", { name: "Farmer or grower", exact: true }).check(); await farmer.getByRole("button", { name: "Next" }).click(); const opened = farmer.waitForURL(/\/portal\?org=[0-9a-f-]{36}/); await farmer.getByRole("button", { name: "Open the account" }).click();
  await farmer.getByRole("button", { name: "None of these. Create mine" }).click({ timeout: 2500 }).catch(() => {}); await opened; const farm = `${PORTAL}/orgs/${new URL(farmer.url()).searchParams.get("org")}`;
  await farmer.setViewportSize({ width: 390, height: 844 }); await farmer.goto(`${farm}/needs`); await farmer.getByRole("button", { name: "Add a need" }).click();
  await f.getByLabel("Name it").fill(need); await f.getByLabel("How much").fill("20"); await f.getByLabel("Counted in").selectOption("tonne"); await f.getByLabel("Budget for all of it").fill("900000"); await expect(f.getByLabel("Currency")).toHaveValue("NGN"); await f.getByRole("button", { name: "Save" }).click(); await expect(f).toHaveCount(0);

  await expect(async () => { await farmer.goto(`${farm}/partners`); await expect(farmer.getByRole("listitem").filter({ hasText: offer }).first()).toBeVisible({ timeout: 1500 }); }).toPass({ timeout: 30_000 });
  const card = farmer.getByRole("main").getByRole("listitem").filter({ hasText: offer }).first(); await expect(card.getByText("Delivers to the country where it is needed.")).toBeVisible(); await expect(card.getByText("above the minimum order of 10 tonnes")).toBeVisible();
  await card.getByRole("button", { name: "Ask to talk" }).click(); await f.getByRole("button", { name: "Send" }).click(); await expect(f.getByText("Get your business checked before you write first to another country").first()).toBeVisible(); await farmer.keyboard.press("Escape");

  await card.getByRole("button", { name: "Find transport" }).click(); await expect(f.getByLabel("Name it")).toHaveValue(`Transport for ${offer}`); await expect(f.getByLabel("How much")).toHaveValue("20"); await farmer.keyboard.press("Escape");

  await maker.goto(`${works}/partners`); await maker.getByRole("button", { name: "They need what we offer" }).click(); const theirs = maker.getByRole("main").getByRole("listitem").filter({ hasText: farmName }).first();
  await expect(theirs.getByText(need)).toBeVisible(); await expect(theirs.getByText(/900.?000/)).toHaveCount(0); await theirs.getByRole("button", { name: "Ask to talk" }).click(); await m.getByRole("button", { name: "Send" }).click(); await expect(theirs.getByText("Asked. Waiting for their answer")).toBeVisible();
  await farmer.goto(`${farm}/partners`); await card.getByRole("link", { name: "They wrote to you. Answer" }).click(); await farmer.getByRole("button", { name: "Accept" }).click(); await expect(farmer.getByRole("main").getByRole("link", { name: "Messages" })).toBeVisible();
  await farmer.getByRole("button", { name: "Step: Contacted" }).click(); await f.getByLabel("Step", { exact: true }).selectOption("negotiating"); await f.getByRole("button", { name: "Save" }).click(); await expect(farmer.getByRole("button", { name: "Step: Agreeing on terms" })).toBeVisible();
  await maker.goto(`${works}/connections`); await expect(maker.getByRole("listitem").filter({ hasText: farmName }).getByRole("button", { name: "Step: Contacted" })).toBeVisible(); // each side keeps its own steps
});

test("one sentence becomes a list, a project and an introduction to the companies that can supply it", async ({ browser }) => {
  test.setTimeout(120_000);
  const id = unique(), project = `Demo road ${id}`, builder = await as(browser, "owner");
  // A visitor reads the list without an account.
  const visitor = await (await browser.newContext()).newPage(); await visitor.goto("/project"); await visitor.getByLabel("Say it in your own words").fill("I won a tender to build a new highway"); await visitor.getByRole("button", { name: "Show what I need" }).click();
  await expect(visitor.getByRole("heading", { name: "Road or highway" })).toBeVisible(); await expect(visitor.getByText("Bitumen")).toBeVisible();
  await visitor.getByRole("link", { name: "Find companies that can supply this" }).click(); await expect(visitor.getByRole("main").getByRole("link", { name: "Join free" })).toBeVisible();

  await builder.goto(`${PORTAL}/orgs`); const works = PORTAL + (await builder.getByRole("main").getByRole("link", { name: "Demo Furniture Works" }).getAttribute("href"));
  await builder.setViewportSize({ width: 390, height: 844 }); await builder.goto(`${works}/supply`); await builder.getByLabel("What will you do?").fill("Build a mill for our village"); await builder.getByRole("button", { name: "Show what I need" }).click();
  await expect(builder.getByRole("button", { name: "Food factory or mill" })).toHaveAttribute("aria-pressed", "true"); await builder.getByLabel("Something else").fill("Maize mill"); await builder.getByRole("button", { name: "Add", exact: true }).click(); await builder.getByLabel("Amount: Maize mill").fill("1");
  await builder.getByLabel("Name of the project").fill(project); await builder.getByRole("button", { name: /^Find companies for \d+ things$/ }).click(); await expect(builder.getByRole("heading", { name: project })).toBeVisible();
  await expect(async () => { await builder.getByRole("button", { name: "Look again" }).click(); await expect(builder.getByRole("link", { name: "Demo Global Mills" }).first()).toBeVisible({ timeout: 1500 }); }).toPass({ timeout: 30_000 }); // nobody in Africa offers it, so the checked seller abroad is shown
  await expect(builder.getByText("We checked the company, not the goods.").first()).toBeVisible(); await builder.getByLabel("Ask Demo Global Mills").check(); await expect(builder.getByRole("button", { name: /^Introduce us to \d+ compan/ })).toBeVisible();
});
