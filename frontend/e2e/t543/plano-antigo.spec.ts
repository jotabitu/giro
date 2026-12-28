// CA-543-43: Nova venda com um Pop (plano de compra antigo guardado): ao escolher a modalidade, as condições começam vazias.
import { mkdirSync } from "node:fs";
import path from "node:path";
import { test, type Page } from "@playwright/test";
import { entrarComo } from "./sessao";

const RAIZ = path.resolve(__dirname, "../../..");
const SAIDA = path.join(RAIZ, "tarefas", "handoffs", "anexos");
const foto = async (page: Page, pasta: string, nome: string) => {
  mkdirSync(path.join(SAIDA, pasta), { recursive: true });
  await page.screenshot({ path: path.join(SAIDA, pasta, `qa-${nome}-${test.info().project.name}.png`), fullPage: true });
};

test("plano de compra antigo", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "bruna");
  const page = await context.newPage();
  await page.goto("/vendas/nova");
  await page.waitForLoadState("networkidle");
  await page.getByRole("button", { name: /Locação com intenção de compra/ }).or(page.getByText("Locação com intenção de compra").first()).click();
  await page.getByRole("button", { name: "Escolher" }).first().click();
  await page.waitForTimeout(800);
  await page.getByRole("searchbox", { name: "Buscar" }).fill("ZQE"); await page.waitForTimeout(800); await page.getByText("ZQE-4N14").first().click();
  await page.waitForTimeout(1500);
  const campos = await page.locator("input:visible").evaluateAll((els) => els.map((e) => `${(e as HTMLInputElement).getAttribute("aria-label") || (e as HTMLInputElement).name || (e as HTMLInputElement).id}=${(e as HTMLInputElement).value}`));
  console.log("CAMPOS", JSON.stringify(campos));
  await foto(page, "T-543", "plano-antigo-condicoes");
  await context.close();
});
