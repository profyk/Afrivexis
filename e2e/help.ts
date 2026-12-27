import { createHmac } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { expect, type Browser, type Locator, type Page } from "@playwright/test";

export const PASSWORD = "demo-only-password-2026", MAIL = process.env.MAIL_URL ?? "http://127.0.0.1:54324";
export const unique = () => Math.random().toString(36).slice(2, 8);
const base32 = (s: string) => Buffer.from([...s.replace(/=+$/, "")].map((c) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0")).join("").match(/.{8}/g)!.map((x) => parseInt(x, 2)));
/** The six digits an authenticator app would show now. */
export function code(secret: string) {
  const c = Buffer.alloc(8); c.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const h = createHmac("sha1", base32(secret)).update(c).digest();
  return String((h.readUInt32BE(h[19] & 15) & 0x7fffffff) % 1e6).padStart(6, "0");
}
/** The six digits in the newest email to this address. */
export async function emailCode(to: string): Promise<string> {
  let found = "";
  await expect.poll(async () => {
    const list = await (await fetch(`${MAIL}/api/v1/search?query=${encodeURIComponent(`to:${to}`)}`)).json(); if (!list.messages?.length) return "";
    const m = await (await fetch(`${MAIL}/api/v1/message/${list.messages[0].ID}`)).json(), code = />\s*(\d{6})\s*</.exec(m.HTML)?.[1] ?? "";
    return found = code;
  }, { timeout: 15_000 }).not.toBe("");
  return found;
}
/** The newest link sent to this address. */
export async function link(to: string): Promise<string> {
  let url = "";
  await expect.poll(async () => {
    const found = await (await fetch(`${MAIL}/api/v1/search?query=${encodeURIComponent(`to:${to}`)}`)).json();
    if (!found.messages?.length) return "";
    const m = await (await fetch(`${MAIL}/api/v1/message/${found.messages[0].ID}`)).json();
    return url = (/href="([^"]*token_hash[^"]*)"/.exec(m.HTML)?.[1] ?? "").replace(/&amp;/g, "&");
  }, { timeout: 15_000 }).not.toBe("");
  return url;
}
/** Opens a page from the side menu of a long area, where the group is closed at first. */
export async function openPage(page: Page, group: string, name: string) {
  const menu = page.getByRole("navigation", { name: "Area" }), head = menu.getByRole("button", { name: new RegExp(`^${group}`) });
  await expect(head).toBeVisible(); if (await head.getAttribute("aria-expanded") === "false") await head.click();
  await menu.getByRole("link", { name }).click();
}
/** The company website has no sign-in. The other three each keep their own. */
export const COMPANY = process.env.E2E_COMPANY_URL ?? "http://company.localhost:3003";
export const SITE = process.env.E2E_URL ?? "http://localhost:3000", ADMIN = process.env.E2E_ADMIN_URL ?? "http://admin.localhost:3001", PORTAL = process.env.E2E_PORTAL_URL ?? "http://portal.localhost:3002";
export async function signIn(page: Page, email: string, secret?: string, at = SITE) {
  await page.goto(`${at}/sign-in`);
  // On a busy computer the page can start its scripts while we type, which empties the first box. Then type again.
  await expect(async () => { await page.getByLabel("Email").fill(email); await page.getByLabel("Password").fill(PASSWORD); await page.waitForTimeout(100); await expect(page.getByLabel("Email")).toHaveValue(email, { timeout: 100 }); }).toPass({ timeout: 8_000 });
  await page.getByRole("main").getByRole("button", { name: "Sign in" }).click();
  if (secret) { await page.getByLabel("Six-digit code").fill(code(secret)); await page.getByRole("button", { name: "Confirm" }).click(); }
  await page.waitForURL(at + (at === ADMIN ? "/admin" : at === PORTAL ? "/portal" : "/account"));
}
const file = (who: string) => `.people/${who}.json`;
/** A page where this demo person is already signed in. */
export const as = async (browser: Browser, who: string) => (await browser.newContext({ storageState: file(who) })).newPage();
/** Turns on two-step sign-in on the open Security page and gives back the key of the authenticator. */
export async function twoStep(page: Page) {
  await page.getByRole("button", { name: "Set up two-step sign-in" }).click();
  const secret = (await page.locator("code").first().textContent())!.trim();
  await page.getByLabel(/code/i).last().fill(code(secret)); await page.getByRole("button", { name: "Turn on" }).click();
  await expect(page.getByRole("button", { name: "Turn off" })).toBeVisible(); return secret;
}
/** Signs a demo person in once for the whole run: staff at the admin address, everyone else on the website and the merchant portal. Staff turn on two-step sign-in the first time. */
export async function remember(browser: Browser, who: string, staff: boolean) {
  mkdirSync(".people", { recursive: true });
  const key = `${process.env.TOTP_DIR ?? ".people"}/totp_${who}`;
  const page = await (await browser.newContext()).newPage();
  await signIn(page, `${who}@demo.test`, staff && existsSync(key) ? readFileSync(key, "utf8").trim() : undefined, staff ? ADMIN : SITE);
  if (!staff) await signIn(page, `${who}@demo.test`, undefined, PORTAL);
  if (staff && !existsSync(key)) { await page.goto(`${ADMIN}/account/security`); writeFileSync(key, await twoStep(page)); }
  await page.context().storageState({ path: file(who) });
}
/** Types a part of a country's name and takes the first match, as a person would. */
export async function country(box: Locator, typed: string) { await expect(box).toHaveRole("combobox"); await expect(box).toHaveAttribute("aria-expanded", /./); await box.fill(typed); await box.press("Enter"); await expect(box).toHaveAttribute("aria-expanded", "false"); }
export const dialog = (page: Page) => page.getByRole("dialog");
/** Fills in the sign-up form and the code from the email. The country comes first, because its list shows that the page is ready. Without one, the country already chosen stays. */
export async function join(p: Page, who: string, to: string, from: string | false = "South Africa") {
  // The website sends the form as a hidden piece first. For a moment that copy is still there beside the real one.
  const see = (label: string | RegExp) => p.getByLabel(label).filter({ visible: true });
  if (from) await country(see("Country"), from); await see("Your name").fill(who); await see("Email").fill(to); await see("Password").fill(PASSWORD);
  await see("I am 18 or older").check(); await see(/I accept the/).check();
  await p.getByRole("main").getByRole("button", { name: /^(Join free|Next: confirm your email)$/ }).click(); await see("Code from the email").fill(await emailCode(to));
}
