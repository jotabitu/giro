import { defineConfig, devices } from "@playwright/test";
// Temporário (T-542): conferência contra a stack da giro/. Não entra no commit.
export default defineConfig({
  testDir: "./e2e/conferencia",
  testMatch: ["**/t542-*.spec.ts"],
  workers: 1,
  timeout: 3 * 60_000,
  use: { ...devices["Desktop Chrome"], channel: "msedge", baseURL: "http://motorapida.localhost:3000", locale: "pt-BR", timezoneId: "America/Sao_Paulo", actionTimeout: 20_000 },
});
