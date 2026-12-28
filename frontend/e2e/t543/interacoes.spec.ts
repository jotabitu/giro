// Interações da conferência da T-543 e da T-544 como Mariana: menus, avisos e diálogos que a leitura não mostra.
import { appendFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import { test, type Page } from "@playwright/test";
import { entrarComo } from "./sessao";

const RAIZ = path.resolve(__dirname, "../../..");
const SAIDA = path.join(RAIZ, "tarefas", "handoffs", "anexos");
const LOG = process.env.QA_LOG ?? path.join(RAIZ, "frontend", "test-results", "t543", "interacoes.txt");
const foto = async (page: Page, pasta: string, nome: string) => {
  mkdirSync(path.join(SAIDA, pasta), { recursive: true });
  await page.screenshot({ path: path.join(SAIDA, pasta, `qa-${nome}-${test.info().project.name}.png`), fullPage: true });
};
const nota = async (page: Page, titulo: string, seletor = "body") => {
  const dlg = page.locator("[role=dialog], [role=alertdialog]");
  const alvo = seletor !== "body" && (await dlg.count()) ? dlg.last() : page.locator("body");
  const texto = (await alvo.innerText()).replace(/\s+/g, " ");
  appendFileSync(LOG, `\n### ${titulo} (${test.info().project.name})\n${texto.slice(0, 3500)}\n`);
};

test("interações", async ({ browser }, info) => {
  mkdirSync(path.dirname(LOG), { recursive: true });
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  const celular = info.project.name === "celular";

  // CA-543-15: ações da ficha (desktop: painel Ações; celular: Mais ações)
  await page.goto("/veiculos/83");
  await page.waitForLoadState("networkidle");
  if (celular) {
    await page.getByRole("button", { name: "Mais ações" }).click();
    await page.waitForTimeout(500);
    await foto(page, "T-543", "ficha-mais-acoes");
    await nota(page, "ficha mais ações", "[role=menu], [role=dialog], body");
    await page.keyboard.press("Escape");
  }

  // CA-543-16: Excluir um veículo com histórico (QXA-4B21, id 42)
  await page.goto("/veiculos/42");
  await page.waitForLoadState("networkidle");
  const excluir = celular ? page.getByRole("button", { name: /Excluir veículo/ }) : page.getByRole("button", { name: "Excluir" });
  await excluir.first().click();
  await page.waitForTimeout(600);
  await foto(page, "T-543", "excluir-com-historico");
  await nota(page, "excluir QXA-4B21", "[role=dialog], [role=alertdialog], body");
  await page.keyboard.press("Escape");

  // CA-543-17: baixa com venda aberta (CDL-0B10, VEN-0002)
  await page.goto("/veiculos/4");
  await page.waitForLoadState("networkidle");
  const baixa = page.getByRole("button", { name: /Dar baixa/ }).or(page.getByRole("menuitem", { name: /Dar baixa/ }));
  if (celular) {
    await page.getByRole("button", { name: "Mais ações" }).click();
    await page.waitForTimeout(400);
  }
  await baixa.first().click();
  await page.waitForTimeout(600);
  const motivo = page.getByRole("radio").first();
  if (await motivo.count()) await motivo.click({ trial: false }).catch(() => {});
  await foto(page, "T-543", "baixa-1");
  await nota(page, "baixa CDL-0B10 (1)", "[role=dialog], body");
  const confirmar = page.getByRole("button", { name: /Confirmar|Dar baixa/ }).last();
  if (await confirmar.isEnabled().catch(() => false)) {
    await confirmar.click();
    await page.waitForTimeout(800);
    await foto(page, "T-543", "baixa-venda-aberta");
    await nota(page, "baixa CDL-0B10 (2)", "[role=dialog], body");
  }
  await context.close();
});
