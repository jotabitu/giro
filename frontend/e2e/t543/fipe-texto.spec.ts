import { test } from "@playwright/test";
import { entrarComo } from "./sessao";
test("fipe texto", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  for (const url of [`/veiculos/${process.env.QA_V ?? 83}`, `/veiculos/${process.env.QA_V ?? 83}/precos`]) {
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    const t = (await page.locator("body").innerText()).replace(/\s+/g, " ");
    const i = t.search(/FIPE/i);
    console.log(`@@ ${info.project.name} ${url}: ${i < 0 ? "SEM FIPE NO TEXTO" : t.slice(Math.max(0, i - 40), i + 140)}`);
  }
  await context.close();
});
