import { defineConfig, devices } from "@playwright/test";
/** Runs against a local stack with demo records: Supabase, the API on 8000, the website on 3000, the admin panel on 3001 and the merchant portal on 3002. */
export default defineConfig({
  testDir: ".", timeout: 60_000, fullyParallel: true, workers: 3, expect: { timeout: 8_000 }, retries: process.env.CI ? 1 : 0, reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { actionTimeout: 8_000, baseURL: process.env.E2E_URL ?? "http://localhost:3000", trace: "retain-on-failure", ...devices["Desktop Chrome"], launchOptions: process.env.CHROME ? { executablePath: process.env.CHROME } : {} },
  projects: [{ name: "sign in", testMatch: "people.setup.ts" }, { name: "journeys", testMatch: "*.spec.ts", dependencies: ["sign in"] }],
});
