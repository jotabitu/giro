// Nova venda como Mariana: escolhe a modalidade, o veículo e o cliente, e olha o que a tela mostra.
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

test("nova venda: locação com compra", async ({ browser }, info) => {
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  const erros: string[] = [];
  page.on("pageerror", (e) => erros.push(e.message));
  await page.goto("/vendas/nova");
  await page.waitForLoadState("networkidle");
  await page.getByRole("button", { name: /Locação com intenção de compra/ }).or(page.getByText("Locação com intenção de compra").first()).click();
  await page.waitForTimeout(500);
  await foto(page, "T-543", "nova-venda-modalidade-compra");
  await page.getByRole("button", { name: "Escolher" }).first().click();
  await page.waitForTimeout(800);
  await foto(page, "T-543", "nova-venda-escolher-veiculo");
  await page.getByText("DNK-9C20").first().click();
  await page.waitForTimeout(800);
  await page.getByLabel("Número de parcelas").fill("104");
  await page.getByLabel("Entrada").fill("1000");
  await page.getByLabel("Juros ao mês").fill("1");
  await page.waitForTimeout(1500);
  await foto(page, "T-543", "nova-venda-compra-preenchida");
  console.log("TEXTO:", (await page.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 3000));
  console.log("ERROS", erros);
  await context.close();
});
