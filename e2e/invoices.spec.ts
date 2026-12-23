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
  await owner.getByRole("navigation", { name: "Area" }).getByRole("link", { name: "Invoices from Afrivexis" }).click(); await owner.getByRole("link", { name: number }).click();
  await expect(owner.getByText(what)).toBeVisible(); await expect(owner.getByRole("heading", { name: "How to pay" })).toBeVisible();
  const [file] = await Promise.all([owner.waitForEvent("download"), owner.getByRole("button", { name: "Download PDF" }).click()]);
  expect(file.suggestedFilename()).toBe(`Afrivexis-invoice-${number}.pdf`); expect(readFileSync(await file.path()).subarray(0, 5).toString()).toBe("%PDF-");

  await money.getByRole("button", { name: "Record a payment" }).click(); await dialog(money).getByLabel("Day it arrived").fill(new Date().toLocaleDateString("en-CA", { timeZone: "Africa/Johannesburg" })); await dialog(money).getByRole("button", { name: "It is paid" }).click();
  await expect(money.getByText("Payment recorded")).toBeVisible(); await owner.reload(); await expect(owner.getByText("Paid", { exact: true })).toBeVisible(); await expect(owner.getByRole("heading", { name: "How to pay" })).toHaveCount(0);
});

test("a merchant invoices its own client, records a part payment and corrects it", async ({ browser }) => {
  const owner = await as(browser, "owner"), client = `Demo client ${unique()}`;
  await owner.goto(`${PORTAL}/orgs`); await owner.getByRole("main").getByRole("link", { name: "Demo Furniture Works" }).click();
  await owner.getByRole("navigation", { name: "Area" }).getByRole("link", { name: "Invoices to clients" }).click(); await owner.getByRole("link", { name: "Make an invoice" }).click();
  await owner.getByRole("button", { name: "Add a client" }).click(); await dialog(owner).getByLabel("Name of the client").fill(client); await dialog(owner).getByLabel("Email").fill(`${unique()}@example.com`); await dialog(owner).getByLabel("Address").fill("3 Example Street, Durban"); await dialog(owner).getByRole("button", { name: "Save" }).click();
  await expect(owner.getByLabel("Client", { exact: true }).locator("option", { hasText: client })).toHaveCount(1); await owner.getByLabel("Client", { exact: true }).selectOption({ label: client });
  await owner.getByLabel("Description").fill("Demo: hours of repair work"); await owner.getByLabel("How many").fill("2.5"); await owner.getByLabel("Price for one").fill("400"); await owner.getByRole("button", { name: "See the invoice" }).click();
  await expect(owner.getByRole("heading", { name: "Draft invoice" })).toBeVisible(); await expect(owner.getByText("R1,150.00")).toBeVisible();
  await owner.getByRole("button", { name: "Send by email" }).click(); await dialog(owner).getByRole("button", { name: "Send it" }).click();
  await expect(owner.getByRole("heading", { level: 1, name: /^Tax invoice INV-\d{5}$/ })).toBeVisible(); await expect(owner.getByText("Afrivexis does not handle this payment")).toBeVisible();
  const [file] = await Promise.all([owner.waitForEvent("download"), owner.getByRole("button", { name: "Download PDF" }).click()]); expect(file.suggestedFilename()).toMatch(/^invoice-INV-\d{5}\.pdf$/);
  await owner.getByRole("button", { name: "Record a payment" }).click(); await dialog(owner).getByLabel("Day it arrived").fill(new Date().toLocaleDateString("en-CA", { timeZone: "Africa/Johannesburg" })); await dialog(owner).getByLabel("Amount").fill("150"); await dialog(owner).getByRole("button", { name: "Save" }).click();
  await expect(owner.getByText("R1,000.00")).toHaveCount(3);
  await owner.getByRole("button", { name: "Make a credit note" }).click(); await dialog(owner).getByLabel("Reason").fill("The client cancelled the order"); await dialog(owner).getByRole("button", { name: "Make it" }).click();
  await expect(owner.getByText("Money to give back")).toBeVisible(); await expect(owner.getByText("Cancelled", { exact: true })).toBeVisible();
});

test("our own team cannot open a merchant's invoice to its client", async ({ browser }) => {
  const owner = await as(browser, "owner"); await owner.goto(`${PORTAL}/orgs`); await owner.getByRole("main").getByRole("link", { name: "Demo Furniture Works" }).click(); await owner.getByRole("navigation", { name: "Area" }).getByRole("link", { name: "Invoices to clients" }).click();
  const row = owner.getByRole("main").getByRole("link", { name: /^INV-/ }).first(); await expect(row).toBeVisible(); const id = (await row.getAttribute("href"))!.split("/").pop();
  const money = await as(browser, "money"), answer = money.waitForRequest((r) => r.url().includes("/api/v1/") && !!r.headers().authorization); await money.goto(`${ADMIN}/admin/invoices`); const seen = await answer;
  const r = await money.request.get(`${new URL(seen.url()).origin}/api/v1/client-invoices/${id}`, { headers: { authorization: seen.headers().authorization } }); expect(r.status()).toBe(404);
});
