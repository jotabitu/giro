import { test } from "@playwright/test";
import path from "node:path";
import { entrarComo } from "./sessao";
const SAIDA = path.resolve(__dirname, "../../../tarefas/handoffs/anexos/T-543");
test("período da vistoria e fim previsto", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  const n = info.project.name;
  for (const [nome, url, re] of [
    ["vistoria-loc-2879", "/locacoes/65/vistoria", /Per[ií]odo.{0,60}/],
    ["vistoria-loc-2875", "/locacoes/61/vistoria", /Per[ií]odo.{0,60}/],
    ["ficha-loc-2879", "/locacoes/65", /Fim previsto.{0,30}|Per[ií]odo.{0,60}/],
  ] as const) {
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    const t = (await page.locator("body").innerText()).replace(/\s+/g, " ");
    console.log(`@@ ${n} ${nome}: ${re.exec(t)?.[0] ?? "NÃO ACHEI"}`);
    await page.screenshot({ path: path.join(SAIDA, `qa-periodo-${nome}-${n}.png`), fullPage: true });
  }
  await context.close();
});
