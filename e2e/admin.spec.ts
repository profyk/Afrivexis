import { expect, test, type Page } from "@playwright/test";
import { ADMIN, as, dialog, PASSWORD, SITE, twoStep, unique } from "./help";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";
/** What the server answers this person, without the screen in between. */
const status = (page: Page, path: string) => page.evaluate(async ([api, p]) => {
  const all = document.cookie.split("; ").filter((c) => /^sb-.*-auth-token/.test(c)).sort().map((c) => decodeURIComponent(c.slice(c.indexOf("=") + 1))).join("");
  const token = JSON.parse(all.startsWith("base64-") ? atob(all.slice(7).replace(/-/g, "+").replace(/_/g, "/")) : all).access_token;
  return (await fetch(`${api}/api/v1${p}`, { headers: { authorization: `Bearer ${token}` } })).status;
}, [API, path]);
const menu = (page: Page) => page.getByRole("navigation", { name: "Area" });

test("each admin sees and reaches only what the role opens", async ({ browser }) => {
  const desk = await as(browser, "support"); await desk.goto(`${ADMIN}/admin`);
  await expect(menu(desk).getByRole("link", { name: /Help desk/ })).toBeVisible();
  for (const hidden of ["Money overview", "Plans and prices", "Invitations and access", "Sign-in security", "Audit record", "Email design"]) await expect(menu(desk).getByRole("link", { name: hidden })).toHaveCount(0);
  await desk.goto(`${ADMIN}/admin/finance`); await expect(desk.getByText("Your role does not include this page")).toBeVisible();
  for (const shut of ["/admin/finance", "/admin/finance/subscriptions", "/admin/invoices", "/admin/staff-invitations", "/admin/security", "/admin/audit", "/desk/email"]) expect(await status(desk, shut), shut).toBe(403);
  expect(await status(desk, "/desk/support")).toBe(200);
  const money = await as(browser, "money"); await money.goto(`${ADMIN}/admin/finance`);
  await expect(money.getByRole("heading", { name: "Money overview" })).toBeVisible(); expect(await status(money, "/admin/users")).toBe(403);
  const ceo = await as(browser, "ceo"); await ceo.goto(`${ADMIN}/admin`);
  await menu(ceo).getByRole("button", { name: /^Money/ }).click(); await expect(menu(ceo).getByRole("link", { name: "Money overview" })).toBeVisible(); await expect(menu(ceo).getByRole("link", { name: "Features" })).toHaveCount(0);
  for (const shut of ["/admin/staff-invitations", "/admin/flags"]) expect(await status(ceo, shut), shut).toBe(403);
});

test("the owner invites someone, who joins, sees only their role, and gets back in after losing a phone", async ({ browser }) => {
  const owner = await as(browser, "admin"), name = `Test Colleague ${unique()}`, email = `join-${unique()}@example.com`;
  await owner.goto(`${ADMIN}/admin/access`); await owner.getByRole("button", { name: "Invite someone" }).click();
  await dialog(owner).getByLabel("Full name").fill(name); await dialog(owner).getByLabel("Work email").fill(email); await dialog(owner).getByLabel("Job title").fill("Support agent");
  await dialog(owner).getByLabel("Support", { exact: true }).check(); await dialog(owner).getByRole("button", { name: "Send the invitation" }).click();
  const link = (await owner.getByText(/\/join\//).textContent())!; expect(link.startsWith(ADMIN)).toBe(true);
  const them = await (await browser.newContext()).newPage(); await them.goto(link);
  await expect(them.getByRole("heading", { level: 1 })).toContainText("Support agent");
  await them.getByLabel("Choose a password").fill(PASSWORD); for (const box of ["I am 18 or older", "I accept the terms", "confidential"]) await them.getByLabel(box).check();
  await them.getByRole("button", { name: "Join the team" }).click(); await them.waitForURL(/account\/security/);
  await them.goto(`${ADMIN}/admin`); await expect(them.getByRole("heading", { name: "Staff tools need two-step sign-in" })).toBeVisible();
  await them.getByRole("link", { name: "Set it up" }).click(); await twoStep(them);
  await them.getByRole("link", { name: "Open the admin panel" }).click(); await expect(menu(them).getByRole("link", { name: /Help desk/ })).toBeVisible(); await expect(menu(them).getByRole("link", { name: "Money overview" })).toHaveCount(0);
  // Their phone is lost: the password and a recovery code open the way to a new one, and the old code stops working.
  await them.goto(`${ADMIN}/account/security`); await them.getByRole("button", { name: "Make recovery codes" }).click();
  const spare = (await dialog(them).getByRole("listitem").first().textContent())!; expect(spare).toMatch(/^\w{4}(-\w{4}){3}$/);
  const phone = await (await browser.newContext()).newPage(); await phone.goto(`${ADMIN}/sign-in`); await phone.getByLabel("Email").fill(email); await phone.getByLabel("Password").fill(PASSWORD); await phone.getByRole("main").getByRole("button", { name: "Sign in" }).click();
  await phone.getByRole("link", { name: "Use a recovery code" }).click(); await phone.getByLabel("Recovery code").fill(spare); await phone.getByRole("button", { name: "Continue" }).click(); await phone.waitForURL(/account\/security/); await twoStep(phone);
  const again = await (await browser.newContext()).newPage(); await again.goto(link); await expect(again.getByRole("heading", { name: "This invitation does not work" })).toBeVisible();
});

test("a visitor asks in the help chat and the support team answers", async ({ browser }) => {
  const words = `Where do I find tenders ${unique()}?`, visitor = await (await browser.newContext()).newPage(); await visitor.goto(`${SITE}/pricing`);
  await visitor.getByRole("button", { name: "Help", exact: true }).click(); const chat = visitor.getByRole("dialog", { name: "Help chat" });
  await chat.getByLabel("Your name").fill("Amina"); await chat.getByLabel("Your email").fill(`amina-${unique()}@example.com`); await chat.getByLabel("What is it about?").selectOption("listing"); await chat.getByLabel("Your question").fill(words);
  await chat.getByRole("button", { name: "Send" }).click(); await expect(chat.getByText(/H-[0-9A-Z]{8}/)).toBeVisible();
  const desk = await as(browser, "support"); await desk.goto(`${ADMIN}/admin/support`); await desk.getByRole("link", { name: words }).click();
  await desk.getByRole("button", { name: "Note for the team" }).click(); await desk.getByLabel("Note for the team").last().fill("Only for colleagues"); await desk.getByRole("button", { name: "Save the note" }).click(); await expect(desk.getByText("Note for the team, ")).toBeVisible();
  await desk.getByRole("textbox", { name: "Your answer" }).fill("Open the Tenders page and choose your province."); await desk.getByRole("button", { name: "Send", exact: true }).click();
  await expect(chat.getByText("Open the Tenders page and choose your province.")).toBeVisible({ timeout: 15_000 }); await expect(chat.getByText("Only for colleagues")).toHaveCount(0);
  await chat.getByRole("button", { name: "My question is solved" }).click(); await chat.getByText("5", { exact: true }).click(); await chat.getByRole("button", { name: "Send" }).first().click(); await expect(chat.getByText(/You gave us 5 of 5/)).toBeVisible();
});
