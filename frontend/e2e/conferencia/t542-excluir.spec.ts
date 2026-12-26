// Temporário (T-542, Excluir a linha): confere no navegador real e tira as capturas. Não entra no commit.
import path from "node:path";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";

let ctx: BrowserContext | undefined;
test.afterEach(async () => {
  if (ctx) await ctx.storageState({ path: process.env.T542_SESSAO! }).catch(() => {});
});
const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-542/excluir");

async function limpar(p: Page) {
  for (let i = 0; i < 20; i++) {
    await p.waitForTimeout(1500);
    if (await p.getByText("Arraste a planilha aqui").locator("visible=true").count()) return;
    const t = p.getByRole("button", { name: "Trocar" }).locator("visible=true");
    if (await t.count()) await t.first().click({ force: true });
  }
}
async function enviar(p: Page, arquivo: string) {
  await p.locator("input[type=file]").first().setInputFiles(arquivo);
  await p.getByRole("button", { name: "Trocar" }).first().waitFor({ timeout: 120_000 });
  await p.getByText(/Todas · \d+|Corrigir \d+ linha|Para ver · \d+|Prontas · \d+/).locator("visible=true").first().waitFor({ timeout: 120_000 });
  await p.waitForLoadState("networkidle");
}

test("excluir", async ({ browser, baseURL }) => {
  test.setTimeout(12 * 60_000);
  ctx = await browser.newContext({ baseURL, storageState: process.env.T542_SESSAO!, locale: "pt-BR", viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  const pedidos: string[] = [];
  p.on("request", (r) => {
    if (r.url().includes("/api/importacoes/")) pedidos.push(`${r.method()} ${r.url().replace(/.*\/api/, "/api")}`);
  });
  const tirar = async (nome: string) => {
    await p.waitForTimeout(700);
    await p.screenshot({ path: path.join(PASTA, `app-${nome}.png`), fullPage: true });
  };
  await p.goto("/veiculos/importar");
  await p.getByRole("heading", { name: /Importar veículos/ }).first().waitFor({ timeout: 120_000 });
  await p.waitForLoadState("networkidle");
  await limpar(p);
  await enviar(p, process.env.T542_LOTE!);
  await p.getByRole("button", { name: /^Todas ·/ }).click();
  const tabela = p.locator('section[aria-label="Conferir"]');
  const chassi = (n: number) => tabela.getByLabel(`Corrigir chassi da linha ${n}`);
  await chassi(6).waitFor({ timeout: 30_000 });
  const linhas = await tabela.locator("tbody tr").count();
  await tirar("excluir-ao-lado-do-editar-desktop");

  // Faz a linha 6 repetir o chassi da 5 (a API marca a 6): depois, tirar a 5 deve deixar a 6 pronta.
  await chassi(5).click();
  await chassi(5).fill(await chassi(6).inputValue());
  await p.keyboard.press("Enter");
  await tabela.locator("tbody tr").filter({ hasText: /repetido|igual/i }).first().waitFor({ timeout: 30_000 });

  const campo4 = await tabela.getByLabel("Corrigir placa da linha 4").elementHandle();
  await tabela.getByRole("button", { name: "Excluir a linha 5 da importação" }).click();
  const dialogo = p.getByRole("dialog");
  await expect(dialogo).toContainText("Excluir a linha 5 da importação?");
  await tirar("confirmacao-desktop");
  const antes = pedidos.length;
  await dialogo.getByRole("button", { name: "Voltar" }).click();
  expect(pedidos.slice(antes).filter((x) => x.includes("ignorar")), "Voltar não manda nada").toEqual([]);

  await tabela.getByRole("button", { name: "Excluir a linha 5 da importação" }).click();
  const antes2 = pedidos.length;
  await dialogo.getByRole("button", { name: "Excluir" }).click();
  await expect(tabela.getByLabel("Corrigir chassi da linha 5")).toHaveCount(0, { timeout: 30_000 });
  await p.waitForTimeout(2000);
  expect(await tabela.locator("tbody tr").count(), "a linha 5 saiu").toBe(linhas - 1);
  expect(await campo4!.evaluate((el) => el.isConnected), "os outros campos não foram trocados").toBe(true);
  expect(pedidos.slice(antes2).filter((x) => x.includes("ignorar")).length).toBe(1);
  await expect(tabela.locator("tbody tr").filter({ has: p.locator("td", { hasText: /^6$/ }) }).first()).toContainText("pronto", { timeout: 30_000 });
  await tirar("linha-tirada-desktop");

  // Celular.
  await p.setViewportSize({ width: 390, height: 844 });
  await p.goto("/veiculos/importar");
  await p.getByRole("heading", { name: /Importar veículos/ }).first().waitFor({ timeout: 120_000 });
  await limpar(p);
  await enviar(p, process.env.T542_LOTE!);
  const bloco = p.locator('section[aria-label="Corrigir linhas"]');
  await bloco.getByRole("button", { name: /Excluir a linha \d+ da importação/ }).first().waitFor({ timeout: 30_000 });
  await tirar("excluir-no-bloco-celular");
  await bloco.getByRole("button", { name: /Excluir a linha \d+ da importação/ }).first().click();
  await tirar("confirmacao-celular");
  await p.getByRole("dialog").getByRole("button", { name: "Voltar" }).click();
  await limpar(p);
});
