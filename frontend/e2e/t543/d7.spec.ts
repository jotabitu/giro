import { test } from "@playwright/test";
import path from "node:path";
import { entrarComo } from "./sessao";
const SAIDA = path.resolve(__dirname, "../../../tarefas/handoffs/anexos/T-543");
test("d7", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  const n = info.project.name;
  for (const [nome, url, re] of [
    ["precos", "/veiculos/83/precos", /Refer[êe]ncia FIPE.{0,60}/],
    ["ficha", "/veiculos/83", /Valores.{0,260}/],
    ["vistoria-loc-2871", "/locacoes/57/vistoria", /Per[ií]odo.{0,50}/],
    ["vistoria-loc-2875", "/locacoes/61/vistoria", /Per[ií]odo.{0,50}/],
  ] as const) {
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    const t = (await page.locator("body").innerText()).replace(/\s+/g, " ");
    console.log(`@@ ${n} ${nome}: ${re.exec(t)?.[0] ?? "NÃO ACHEI"}`);
    await page.screenshot({ path: path.join(SAIDA, `qa-d7-${nome}-${n}.png`), fullPage: true });
  }
  await context.close();
});
