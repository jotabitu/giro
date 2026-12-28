// Detalhe da venda com compra e "Gerar locação" (VEN-0007) como Mariana, em 1440 e 390 px.
import { appendFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import { test, type Page } from "@playwright/test";
import { entrarComo } from "./sessao";

const RAIZ = path.resolve(__dirname, "../../..");
const SAIDA = path.join(RAIZ, "tarefas", "handoffs", "anexos", "T-543");
const VENDA = process.env.QA_VENDA ?? "7";
const foto = async (page: Page, nome: string) => {
  mkdirSync(SAIDA, { recursive: true });
  await page.screenshot({ path: path.join(SAIDA, `qa-${nome}-${test.info().project.name}.png`), fullPage: true });
};
test("gerar locação", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  const erros: string[] = [];
  page.on("pageerror", (e) => erros.push(e.message));
  await page.goto(`/vendas/${VENDA}`);
  await page.waitForLoadState("networkidle");
  await foto(page, "venda-compra-detalhe");
  const t = async () => (await page.locator("body").innerText()).replace(/\s+/g, " ");
  appendFileSync(process.env.QA_LOG ?? "gerar.txt", `\n## detalhe ${info.project.name}: ${(await t()).slice(0, 2500)}\n`);
  const passo = page.getByRole("button", { name: /Locação/ }).or(page.getByRole("link", { name: /Locação/ }));
  if (await passo.count()) await passo.first().click().catch(() => {});
  await page.waitForTimeout(500);
  await foto(page, "venda-compra-passo-locacao");
  const gerar = page.getByRole("button", { name: "Gerar locação" });
  appendFileSync(process.env.QA_LOG ?? "gerar.txt", `\n## botão Gerar locação ${info.project.name}: ${await gerar.count()} | erros ${JSON.stringify(erros)}\n`);
  if (info.project.name === "desktop" && (await gerar.count())) {
    await gerar.first().click();
    await page.waitForTimeout(2500);
    await foto(page, "venda-compra-gerada");
    appendFileSync(process.env.QA_LOG ?? "gerar.txt", `\n## depois de gerar: ${(await t()).slice(0, 1500)}\n`);
  }
  await context.close();
});
