import { defineConfig, devices } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e/conferencia",
  testMatch: ["**/t503-proposta*.spec.ts"],
  workers: 1,
  use: { ...devices["Desktop Chrome"], baseURL: "http://motorapida.localhost:3100" },
});
