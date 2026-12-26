import { defineConfig, devices } from "@playwright/test";
/** The phone app with made-up records inside it, opened from one file. It needs no server. See docs/TESTING.md. */
export default defineConfig({
  testDir: ".", testMatch: "phone.journey.ts", outputDir: "test-results/phone", timeout: 60_000, expect: { timeout: 8_000 }, retries: process.env.CI ? 1 : 0, reporter: "list",
  use: { ...devices["Pixel 7"], viewport: { width: 360, height: 780 }, actionTimeout: 8_000, trace: "retain-on-failure", launchOptions: process.env.CHROME ? { executablePath: process.env.CHROME } : {} },
  projects: [{ name: "light", use: { colorScheme: "light" } }, { name: "dark", use: { colorScheme: "dark" } }],
});
