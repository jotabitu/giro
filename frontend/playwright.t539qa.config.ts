import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e/t539qa",
  testMatch: "**/*.spec.ts",
  workers: 1,
  retries: 0,
  timeout: 20 * 60_000,
  reporter: [["list"]],
  use: { channel: "msedge" },
  outputDir: "test-results/t539qa",
});
