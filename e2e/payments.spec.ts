import { expect, test, type Page } from "@playwright/test";
import { ADMIN, as, dialog, PORTAL, unique } from "./help";

/** Someone pays on the page of the stand-in for Paystack. No money moves. */
const pay = async (page: Page, how: string) => { await page.waitForURL(/localhost:8020/); await page.getByRole("button", { name: how }).click(); };
const flag = async (page: Page, who: string) => {
  await page.goto(`${ADMIN}/admin/features`); await page.getByRole("listitem").filter({ hasText: "Keep off until a payment provider" }).getByRole("button", { name: "Change" }).click();
  await dialog(page).getByLabel("Who can use it?").selectOption({ label: who }); await dialog(page).getByLabel("Reason").fill("Trying the payments"); await dialog(page).getByRole("button", { name: "Save" }).click(); await expect(dialog(page)).toHaveCount(0);
};
const untested = async (page: Page, plan: string, on: boolean) => {
  await page.goto(`${ADMIN}/admin/plans`); await page.getByRole("row").filter({ hasText: plan }).first().getByRole("button", { name: "Edit" }).click();
  await dialog(page).getByLabel("Mark as an untested price").setChecked(on); await dialog(page).getByRole("button", { name: "Save" }).click(); await expect(dialog(page)).toHaveCount(0);
};
test.describe.configure({ mode: "serial" });
test.beforeAll(async ({ browser }) => { const page = await as(browser, "admin"); await untested(page, "Professional", false); await untested(page, "Business", false); await flag(page, "Everyone"); await page.close(); });
test.afterAll(async ({ browser }) => { const page = await as(browser, "admin"); await flag(page, "Nobody"); await untested(page, "Professional", true); await untested(page, "Business", true); await page.close(); });

test("a member buys a plan, stops it, goes on with it and takes the money back", async ({ browser }) => {
  const page = await as(browser, "youth"); await page.goto("/account/plan?plan=professional"); // the page with prices links here, and is kept for some minutes
  await expect(page.getByRole("heading", { name: "Check your order" })).toBeVisible(); await expect(page.getByText("No real money moves")).toBeVisible();
  await page.getByRole("button", { name: /^Pay R/ }).click(); await pay(page, "Let the bank say no");
  await expect(page.getByRole("heading", { name: "The payment did not go through" })).toBeVisible(); await page.getByRole("link", { name: "Try again" }).click();
  await page.getByRole("button", { name: /^Pay R/ }).click(); await pay(page, "Pay with a test card");
  await expect(page.getByRole("heading", { name: "Thank you, it is paid" })).toBeVisible(); await page.getByRole("link", { name: "See your plan" }).click();
  await expect(page.getByText(/ending in 4081/)).toBeVisible();
  await page.getByRole("button", { name: "Stop the plan" }).click(); await dialog(page).getByRole("button", { name: "Stop the plan" }).click(); await expect(page.getByText("Nothing more is taken")).toBeVisible();
  await page.getByRole("button", { name: "Keep my plan" }).click(); await expect(page.getByText(/We take the next payment from your card/)).toBeVisible();
  await page.getByRole("button", { name: "Get my money back" }).click(); await dialog(page).getByRole("button", { name: "End it and pay me back" }).click();
  await expect(page.getByRole("heading", { name: "Choose a paid plan" })).toBeVisible(); await expect(page.getByRole("button", { name: "Stop the plan" })).toHaveCount(0);
  const money = await as(browser, "money"); await money.goto(`${ADMIN}/admin/payments`); await expect(money.getByRole("row").filter({ hasText: "Demo Young Person" }).filter({ hasText: "Given back" }).first()).toBeVisible();
});

test("a merchant pays an invoice from its bank, and finance refunds a part", async ({ browser }) => {
  const money = await as(browser, "money"), what = `Demo: training ${unique()}`; await money.goto(`${ADMIN}/admin/invoices`); await money.getByText("Make an invoice", { exact: true }).click();
  await money.getByLabel("Organisation name").fill("Demo Furniture"); await money.getByRole("search").filter({ has: money.getByLabel("Organisation name") }).getByRole("button", { name: "Search" }).click();
  await money.getByRole("listitem").filter({ hasText: "Demo Furniture Works" }).getByRole("button", { name: "Make an invoice" }).click();
  await dialog(money).getByLabel("Description").fill(what); await dialog(money).getByLabel("How many").fill("1"); await dialog(money).getByLabel("Price for one").fill("480"); await dialog(money).getByRole("button", { name: "Save the draft" }).click();
  await money.getByRole("button", { name: "Send the invoice" }).click(); await dialog(money).getByRole("button", { name: "Send it" }).click();
  const title = money.getByRole("heading", { level: 1, name: /^Invoice AFX-/ }); await expect(title).toBeVisible(); const number = (await title.textContent())!.replace("Invoice ", "");

  const owner = await as(browser, "owner"); await owner.goto(`${PORTAL}/orgs`); await owner.getByRole("main").getByRole("link", { name: "Demo Furniture Works" }).click();
  await owner.getByRole("navigation", { name: "Area" }).getByRole("link", { name: "Invoices from Afrivexis" }).click(); await owner.getByRole("link", { name: number }).click();
  await owner.getByRole("button", { name: "Pay by card or from your bank" }).click(); await pay(owner, "Pay from a test bank account");
  await expect(owner.getByRole("heading", { name: "Thank you, it is paid" })).toBeVisible(); expect(owner.url()).toContain(`${PORTAL}/orgs/`);
  await owner.getByRole("link", { name: "Open the invoice" }).click(); await expect(owner.getByText("Paid", { exact: true })).toBeVisible(); await expect(owner.getByRole("button", { name: "Pay by card or from your bank" })).toHaveCount(0);

  await money.reload(); await expect(money.getByRole("button", { name: "Not paid after all" })).toHaveCount(0); await money.getByRole("link", { name: "Open the payment or refund it" }).click();
  await money.getByRole("button", { name: "Refund", exact: true }).click(); await dialog(money).getByLabel("Amount").fill("100"); await dialog(money).getByLabel("Reason").fill("One person could not come"); await dialog(money).getByRole("button", { name: "Give it back" }).click();
  await expect(money.getByText("Part given back")).toBeVisible(); await expect(money.getByRole("heading", { name: "Money back" })).toBeVisible();
});
