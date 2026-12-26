// Conferência das telas da T-543 e da T-544 como Mariana (administradora), em 1440 e 390 px.
// Só leitura: abre cada tela, guarda a captura e confere os textos que os critérios pedem ou proíbem.
import { mkdirSync, writeFileSync, appendFileSync } from "node:fs";
import path from "node:path";
import { test, type Page } from "@playwright/test";
import { entrarComo } from "./sessao";

const RAIZ = path.resolve(__dirname, "../../..");
const SAIDA = path.join(RAIZ, "tarefas", "handoffs", "anexos");
const LOG = process.env.QA_LOG ?? path.join(RAIZ, "frontend", "test-results", "t543", "log.txt");

async function tela(page: Page, pasta: "T-543" | "T-544", nome: string, url: string, quando: (p: Page) => Promise<void> = async () => {}) {
  await page.goto(url);
  await page.waitForLoadState("networkidle");
  await quando(page);
  await page.waitForTimeout(400);
  mkdirSync(path.join(SAIDA, pasta), { recursive: true });
  const arq = path.join(SAIDA, pasta, `qa-${nome}-${test.info().project.name}.png`);
  await page.screenshot({ path: arq, fullPage: true });
  const texto = (await page.locator("body").innerText()).replace(/\s+/g, " ");
  const rolagem = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  appendFileSync(LOG, `\n### ${nome} ${test.info().project.name} (${url}) rolagem lateral: ${rolagem}\n${texto.slice(0, 6000)}\n`);
  return texto;
}

test("telas", async ({ browser }, info) => {
  mkdirSync(path.dirname(LOG), { recursive: true });
  writeFileSync(LOG, `# ${info.project.name}\n`);
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  const rotas: [string, string, string][] = [
    ["T-543", "inicio", "/inicio"],
    ["T-543", "frota", "/veiculos"],
    ["T-543", "ficha-migrado-pve", "/veiculos/83"],
    ["T-543", "ficha-sem-valor", "/veiculos/39"],
    ["T-543", "ficha-reservado-venda", "/veiculos/37"],
    ["T-543", "precos", "/veiculos/4/precos"],
    ["T-543", "vendas", "/vendas"],
    ["T-543", "vitrine", "/vendas/vitrine"],
    ["T-543", "aprovacoes", "/aprovacoes"],
    ["T-543", "regras", "/admin/regras-de-negocio"],
    ["T-543", "marca", "/admin/marca"],
    ["T-543", "configuracoes", "/admin/configuracoes"],
    ["T-543", "nova-locacao", "/locacoes/nova"],
    ["T-543", "nova-venda", "/vendas/nova"],
    ["T-543", "venda-locacao-compra", "/vendas/4"],
    ["T-544", "venda-entrada-parcelas", "/vendas/6"],
  ];
  for (const [pasta, nome, url] of rotas) {
    await tela(page, pasta as "T-543" | "T-544", nome, url);
  }
  await context.close();
});
