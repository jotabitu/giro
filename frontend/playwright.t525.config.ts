import { defineConfig, devices } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e/conferencia",
  testMatch: ["**/t525-*.spec.ts"],
  workers: 1,
  use: { ...devices["Desktop Chrome"], channel: "msedge", actionTimeout: 20_000 },
});
