import { defineConfig, devices } from "@playwright/test";

// T-543 e T-544 · conferência do QA na stack local. Config própria: não mexe no banco nem no relógio.
export default defineConfig({
  testDir: "./e2e/t543",
  testMatch: "**/*.spec.ts",
  workers: 1,
  retries: 0,
  timeout: 5 * 60_000,
  reporter: [["list"]],
  outputDir: "test-results/t543",
  use: { channel: "msedge", baseURL: "http://motorapida.localhost:3000", locale: "pt-BR", timezoneId: "America/Sao_Paulo", actionTimeout: 15_000, navigationTimeout: 45_000 },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "celular", use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
});
