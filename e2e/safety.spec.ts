import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { as, code, dialog, join, link, PASSWORD, PORTAL, signIn, twoStep, unique } from "./help";

/** A new member with two-step sign-in, and the key of the authenticator. */
async function careful(page: Page, who: string) {
  const email = `${who}-${unique()}@demo.test`; await page.goto("/sign-up"); await join(page, "Careful Demo", email); await page.waitForURL("**/welcome");
  await page.goto("/account/security"); return { email, secret: await twoStep(page) };
}
const password = async (page: Page, email: string) => { await page.goto("/sign-in"); await page.getByLabel("Email").fill(email); await page.getByLabel("Password").fill(PASSWORD); await page.getByRole("main").getByRole("button", { name: "Sign in" }).click(); };
/** An authenticator code works once, so wait for the next one. */
const next = async (secret: string, used: string) => { await expect.poll(() => code(secret), { timeout: 35_000 }).not.toBe(used); return code(secret); };

test("a password alone does not open an account with two-step sign-in, and neither does the email", async ({ page, browser }) => {
  test.setTimeout(150_000);
  const { email, secret } = await careful(page, "careful"), thief = await (await browser.newContext()).newPage(); let used = code(secret);
  await password(thief, email); await expect(thief.getByLabel("Six-digit code")).toBeVisible();
  // Walking around the question leads back to it, and public pages stay open.
  await thief.goto("/account/privacy"); await thief.waitForURL(/\/sign-in\?next=%2Faccount%2Fprivacy/); await expect(thief.getByLabel("Six-digit code")).toBeVisible();
  await thief.goto("/recover"); await thief.getByLabel("Recovery code").fill("ABCD-EFGH-JKLM-NPQR"); await thief.getByRole("button", { name: "Continue" }).click(); await expect(thief.getByRole("alert").first()).toBeVisible();
  // Someone who can read the email still needs the phone to choose a new password.
  await thief.context().clearCookies(); await thief.goto("/reset-password"); await thief.getByLabel("Email").fill(email); await thief.getByRole("button", { name: "Send me a link" }).click(); await expect(thief.getByText("Check your email")).toBeVisible();
  await expect.poll(async () => link(email)).toContain("recovery"); await thief.goto(await link(email)); await thief.getByRole("button", { name: "Choose a new password" }).click();
  await thief.getByLabel("New password").fill("another-long-password-77"); await thief.getByLabel("Six-digit code").fill("000000"); await thief.getByRole("button", { name: "Save new password" }).click(); await expect(thief.getByText("That code did not work")).toBeVisible();
  // The owner has the phone, so for them it works, and other devices are signed out.
  used = await next(secret, used); await thief.getByLabel("New password").fill("another-long-password-77"); await thief.getByLabel("Six-digit code").fill(used); await thief.getByRole("button", { name: "Save new password" }).click(); await thief.waitForURL("**/account");
  await page.goto("/account/security"); await expect(page.getByRole("link", { name: "Sign in" }).first()).toBeVisible();
});

test("a member with two-step sign-in changes the password with a code", async ({ page }) => {
  test.setTimeout(100_000);
  const { secret } = await careful(page, "change"), used = code(secret); await page.getByRole("button", { name: "Change password" }).click();
  await dialog(page).getByLabel("Six-digit code from your authenticator app").fill(await next(secret, used)); await dialog(page).getByLabel("New password").fill("another-long-password-88"); await dialog(page).getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Password changed")).toBeVisible();
});

test("signing out a lost phone from another device works at once", async ({ page, browser }) => {
  const email = `two-${unique()}@demo.test`; await page.goto("/sign-up"); await join(page, "Two Devices", email); await page.waitForURL("**/welcome");
  const phone = await (await browser.newContext()).newPage(); await signIn(phone, email); await expect(phone.getByRole("heading", { level: 1 })).toBeVisible();
  await page.goto("/account/security"); await page.getByRole("button", { name: "Sign out", exact: true }).click(); await expect(page.getByRole("button", { name: "Sign out", exact: true })).toHaveCount(0);
  await phone.goto("/account"); await expect(phone.getByText("Please sign in to see this")).toBeVisible(); await expect(page.getByText("This device")).toBeVisible();
});

test("someone takes a copy of their data, then closes the account for good", async ({ page }) => {
  const email = `leaving-${unique()}@demo.test`; await page.goto("/sign-up"); await join(page, "Leaving Demo", email); await page.waitForURL("**/welcome");
  await page.goto("/account/privacy"); const file = page.waitForEvent("download"); await page.getByRole("button", { name: "Download my data" }).click();
  const data = JSON.parse(readFileSync(await (await file).path(), "utf8")); expect(data.account[0].email).toBe(email); expect(data).toHaveProperty("results");
  await page.getByRole("button", { name: "Delete now" }).click(); await dialog(page).getByRole("button", { name: "Delete now" }).click(); await page.waitForURL((u) => u.pathname === "/");
  await password(page, email); await expect(page.getByText("The email or password is not right.")).toBeVisible();
});

test("a stranger who knows the address of a business sees none of its private pages", async ({ browser }) => {
  const owner = await as(browser, "owner"); await owner.goto(`${PORTAL}/orgs`); const base = PORTAL + await owner.locator("main a[href^='/orgs/']:not([href='/orgs/new'])").first().getAttribute("href");
  await owner.goto(`${base}/team`); await expect(owner.locator("main").getByText(/@demo\.test/).first()).toBeVisible(); const secret = (await owner.locator("main").innerText()).match(/\S+@demo\.test/)![0];
  const stranger = await as(browser, "youth"), answers: number[] = []; stranger.on("response", (r) => { if (/\/api\/v1\/organisations\//.test(r.url()) && r.request().method() === "GET") answers.push(r.status()); });
  for (const part of ["", "/team", "/settings", "/company", "/invoices"]) { await stranger.goto(base + part); await stranger.waitForLoadState("networkidle"); expect(await stranger.locator("main").innerText()).not.toContain(secret); }
  expect(answers.length).toBeGreaterThan(0); expect(answers.filter((x) => x < 400)).toEqual([]);
});
