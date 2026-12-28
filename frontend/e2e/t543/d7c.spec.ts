import { test } from "@playwright/test";
import { entrarComo } from "./sessao";
test("fim previsto", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  await page.goto("/locacoes/57");
  await page.waitForLoadState("networkidle");
  const t = (await page.locator("body").innerText()).replace(/\s+/g, " ");
  console.log(`@@ ${info.project.name}: ${[...t.matchAll(/(Fim previsto|Início|Período).{0,40}/g)].map((m) => m[0]).join(" || ")}`);
  await context.close();
});
