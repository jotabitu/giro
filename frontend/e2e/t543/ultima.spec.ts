import { mkdirSync } from "node:fs";
import path from "node:path";
import { test } from "@playwright/test";
import { entrarComo } from "./sessao";
const SAIDA = path.resolve(__dirname, "../../../tarefas/handoffs/anexos/T-543");
test("ultima parcela", async ({ browser }, info) => {
  test.skip(info.project.name !== "desktop");
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  mkdirSync(SAIDA, { recursive: true });
  for (const [nome, url] of [["loc-2874-ficha", "/locacoes/60"], ["loc-2872-ficha", "/locacoes/58"], ["ven-0023-detalhe", "/vendas/26"]]) {
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    const t = (await page.locator("body").innerText()).replace(/\s+/g, " ");
    const achados = [...t.matchAll(/.{0,60}(Última parcela|Parcela 10\d de 104|parcela 104|caução cobre|paga com a caução).{0,80}/gi)].map((m) => m[0]);
    console.log(`@@ ${nome} ${page.url().replace(/^https?:\/\/[^/]+/, "")}: ${achados.length ? achados.join(" || ") : "NENHUM TEXTO DE ÚLTIMA PARCELA"}`);
    await page.screenshot({ path: path.join(SAIDA, `qa-${nome}.png`), fullPage: true });
  }
  await context.close();
});
