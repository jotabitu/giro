import { defineConfig, devices } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e/t525qa",
  testMatch: "**/*.spec.ts",
  workers: 1,
  retries: 0,
  timeout: 5 * 60_000,
  reporter: [["list"]],
  outputDir: "test-results/t525qa",
  use: { baseURL: "http://admin.localhost:3000", locale: "pt-BR", timezoneId: "America/Sao_Paulo", actionTimeout: 15_000, navigationTimeout: 30_000 },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "celular", use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
});
