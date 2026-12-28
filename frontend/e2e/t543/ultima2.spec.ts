import { test } from "@playwright/test";
import { entrarComo } from "./sessao";
test("pagamentos", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  await page.goto(`/locacoes/${process.env.QA_LOC ?? 58}`);
  await page.waitForLoadState("networkidle");
  const t = (await page.locator("body").innerText()).replace(/\s+/g, " ");
  const i = t.search(/(Parcela )?103\b/);
  const j = t.indexOf("Caução", i);
  console.log(`@@ ${info.project.name}: ${t.slice(i, j + 160)}`);
  await page.getByText(/^(Parcela )?104$/).first().scrollIntoViewIfNeeded().catch(() => {});
  await page.screenshot({ path: `../tarefas/handoffs/anexos/T-543/qa-loc-2872-parcela-104-loc${process.env.QA_LOC ?? 58}-${info.project.name}.png` });
  await context.close();
});
