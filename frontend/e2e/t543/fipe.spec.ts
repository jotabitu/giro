// CA-543-13: a referência FIPE da rotina aparece na ficha, na tela de preços e na Nova venda, só para leitura.
import { appendFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import { test } from "@playwright/test";
import { entrarComo } from "./sessao";

const RAIZ = path.resolve(__dirname, "../../..");
const SAIDA = path.join(RAIZ, "tarefas", "handoffs", "anexos", "T-543");
test("fipe", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  mkdirSync(SAIDA, { recursive: true });
  for (const [nome, url] of [["fipe-ficha", "/veiculos/83"], ["fipe-precos", "/veiculos/83/precos"]]) {
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    await page.screenshot({ path: path.join(SAIDA, `qa-${nome}-${info.project.name}.png`), fullPage: true });
    const t = (await page.locator("body").innerText()).replace(/\s+/g, " ");
    appendFileSync(process.env.QA_LOG ?? "fipe.txt", `\n## ${nome} ${info.project.name}: ${/Refer[êe]ncia FIPE[^.]{0,90}/.exec(t)?.[0] ?? "SEM REFERÊNCIA"} | campo digitável de FIPE: ${await page.getByLabel(/FIPE/i).evaluateAll((e) => e.map((x) => x.tagName + ":" + (x as HTMLInputElement).type))}\n`);
  }
  await context.close();
});
