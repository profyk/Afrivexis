import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { ADMIN, as, dialog, PORTAL, unique } from "./help";

test("finance sends an invoice, the merchant downloads it, and the payment is recorded", async ({ browser }) => {
  const money = await as(browser, "money"), what = `Demo: training day ${unique()}`;
  await money.goto(`${ADMIN}/admin/invoices/company`); await expect(money.getByText("Only the owner can change these details")).toBeVisible(); await expect(money.getByRole("button", { name: "Change", exact: true })).toHaveCount(0);
  await money.goto(`${ADMIN}/admin/invoices`); await money.getByText("Make an invoice", { exact: true }).click();
  await money.getByLabel("Organisation name").fill("Demo Furniture"); await money.getByRole("search").filter({ has: money.getByLabel("Organisation name") }).getByRole("button", { name: "Search" }).click();
  await money.getByRole("listitem").filter({ hasText: "Demo Furniture Works" }).getByRole("button", { name: "Make an invoice" }).click();
  const form = dialog(money); await form.getByLabel("Description").fill(what); await form.getByLabel("How many").fill("2"); await form.getByLabel("Price for one").fill("1250.50"); await form.getByRole("button", { name: "Save the draft" }).click();
  await expect(money.getByRole("heading", { name: "Draft invoice" })).toBeVisible(); await expect(money.getByText("R2,501.00").first()).toBeVisible();
  await money.getByRole("button", { name: "Send the invoice" }).click(); await dialog(money).getByRole("button", { name: "Send it" }).click();
  const title = money.getByRole("heading", { level: 1, name: /^Invoice AFX-\d{4}-\d{5}$/ }); await expect(title).toBeVisible(); const number = (await title.textContent())!.replace("Invoice ", "");

  const owner = await as(browser, "owner"); await owner.goto(`${PORTAL}/orgs`); await owner.getByRole("main").getByRole("link", { name: "Demo Furniture Works" }).click();
  await owner.getByRole("navigation", { name: "Area" }).getByRole("link", { name: "Invoices" }).click(); await owner.getByRole("link", { name: number }).click();
  await expect(owner.getByText(what)).toBeVisible(); await expect(owner.getByRole("heading", { name: "How to pay" })).toBeVisible();
  const [file] = await Promise.all([owner.waitForEvent("download"), owner.getByRole("button", { name: "Download PDF" }).click()]);
  expect(file.suggestedFilename()).toBe(`Afrivexis-invoice-${number}.pdf`); expect(readFileSync(await file.path()).subarray(0, 5).toString()).toBe("%PDF-");

  await money.getByRole("button", { name: "Record a payment" }).click(); await dialog(money).getByLabel("Day it arrived").fill(new Date().toLocaleDateString("en-CA", { timeZone: "Africa/Johannesburg" })); await dialog(money).getByRole("button", { name: "It is paid" }).click();
  await expect(money.getByText("Payment recorded")).toBeVisible(); await owner.reload(); await expect(owner.getByText("Paid", { exact: true })).toBeVisible(); await expect(owner.getByRole("heading", { name: "How to pay" })).toHaveCount(0);
});
