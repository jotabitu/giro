import { defineConfig, devices } from "@playwright/test";

// T-418 · conferência da Vitrine (VEN-20 a VEN-23). Config própria; os fluxos que mudam dados dizem isso no nome.
export default defineConfig({
  testDir: "./e2e/t418",
  testMatch: "**/*.spec.ts",
  workers: 1,
  retries: 0,
  timeout: 5 * 60_000,
  reporter: [["list"]],
  outputDir: "test-results/t418",
  use: { baseURL: "http://motorapida.localhost:3000", locale: "pt-BR", timezoneId: "America/Sao_Paulo", actionTimeout: 15_000, navigationTimeout: 30_000, acceptDownloads: true },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "celular", use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
});
