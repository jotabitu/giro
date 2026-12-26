// Temporário (T-542): a outra linha afetada pela correção (PR 914) se atualiza sem recarregar a tabela. Não entra no commit.
import path from "node:path";
import { expect, test, type BrowserContext } from "@playwright/test";

let ctx: BrowserContext | undefined;
test.afterEach(async () => {
  if (ctx) await ctx.storageState({ path: process.env.T542_SESSAO! }).catch(() => {});
});

test("outras linhas", async ({ browser, baseURL }) => {
  test.setTimeout(10 * 60_000);
  ctx = await browser.newContext({ baseURL, storageState: process.env.T542_SESSAO!, locale: "pt-BR", viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  const pasta = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-542/editar");
  await p.goto("/veiculos/importar");
  await p.getByRole("heading", { name: /Importar veículos/ }).first().waitFor({ timeout: 120_000 });
  await p.waitForLoadState("networkidle");
  for (let i = 0; i < 20; i++) {
    await p.waitForTimeout(1500);
    if (await p.getByText("Arraste a planilha aqui").locator("visible=true").count()) break;
    const t = p.getByRole("button", { name: "Trocar" }).locator("visible=true");
    if (await t.count()) await t.first().click({ force: true });
  }
  await p.locator("input[type=file]").first().setInputFiles(process.env.T542_LOTE!);
  await p.getByRole("button", { name: "Trocar" }).first().waitFor({ timeout: 120_000 });
  await p.getByText(/Todas · \d+/).locator("visible=true").first().waitFor({ timeout: 120_000 });
  await p.getByRole("button", { name: /^Todas ·/ }).click();
  const tabela = p.locator('section[aria-label="Conferir"]');
  const chassi = (n: number) => tabela.getByLabel(`Corrigir chassi da linha ${n}`);
  await chassi(6).waitFor({ timeout: 30_000 });
  const linhas = await tabela.locator("tbody tr").count();
  const campo6 = await chassi(6).elementHandle();
  const valor6 = await chassi(6).inputValue();
  // Pedidos de linhas depois do salvamento: esperados (atualização em segundo plano), mas sem "Carregando as linhas".
  let carregou = false;
  const olhar = setInterval(async () => {
    if (await p.getByText("Carregando as linhas").locator("visible=true").count().catch(() => 0)) carregou = true;
  }, 50);
  await chassi(5).click();
  await chassi(5).fill(valor6);
  await p.keyboard.press("Enter");
  await tabela.locator("tbody tr").filter({ hasText: /repetido|igual/i }).first().waitFor({ timeout: 30_000 });
  await p.waitForTimeout(1500);
  clearInterval(olhar);
  const linha6 = tabela.locator("tbody tr").filter({ has: p.locator("td", { hasText: /^6$/ }) }).first();
  console.log("LINHA 6:", (await linha6.textContent())?.replace(/\s+/g, " "));
  expect(await linha6.textContent()).toMatch(/repetido|igual/i);
  expect(await tabela.locator("tbody tr").count(), "a tabela tem as mesmas linhas").toBe(linhas);
  expect(await campo6!.evaluate((el) => el.isConnected), "o campo da linha 6 é o mesmo (não remontou)").toBe(true);
  expect(await p.evaluate(() => document.activeElement?.getAttribute("aria-label"))).toBe("Corrigir chassi da linha 5");
  expect(carregou, "a tabela não mostrou 'Carregando as linhas'").toBe(false);
  await p.screenshot({ path: path.join(pasta, "app-conferir-outra-linha-afetada-desktop.png"), fullPage: true });
  // Desfaz: outro chassi na linha 5, e a 6 volta a ficar pronta.
  await p.keyboard.press("Control+A");
  await p.keyboard.type("9C2KC2210PR100099");
  await p.keyboard.press("Enter");
  await expect(linha6).toContainText("pronto", { timeout: 30_000 });
  await tabela.locator("tbody tr").first().waitFor();
  // Limpa a importação de teste.
  for (let i = 0; i < 8; i++) {
    const t = p.getByRole("button", { name: "Trocar" }).locator("visible=true");
    if (!(await t.count())) break;
    await t.first().click({ force: true });
    await p.waitForTimeout(2000);
  }
});
