import { test } from "@playwright/test";
import path from "node:path";
const SAIDA = path.resolve(__dirname, "../../../tarefas/handoffs/anexos/T-543");
test("site: veículo reservado", async ({ page }, info) => {
  await page.goto("/vitrine/honda-biz-125-erm6bu7c");
  await page.waitForLoadState("networkidle");
  console.log("@@", info.project.name, (await page.locator("body").innerText()).replace(/\s+/g, " ").slice(0, 300));
  await page.screenshot({ path: path.join(SAIDA, `qa-site-reservado-404-${info.project.name}.png`), fullPage: true });
  await page.goto("/vitrine");
  await page.waitForLoadState("networkidle");
  console.log("@@ lista", info.project.name, (await page.locator("body").innerText()).replace(/\s+/g, " ").slice(0, 300));
  await page.screenshot({ path: path.join(SAIDA, `qa-site-sem-veiculo-${info.project.name}.png`), fullPage: true });
});
