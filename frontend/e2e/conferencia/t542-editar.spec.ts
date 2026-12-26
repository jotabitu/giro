// Temporário (T-542, PR do Conferir editável): confere no navegador real o foco, os pedidos e a rolagem, e tira as capturas. Não entra no commit.
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import type { BrowserContext } from "@playwright/test";
let ctx: BrowserContext | undefined;
test.afterEach(async () => {
  // A sessão roda o refresh a cada uso: guarda sempre, também quando o teste falha.
  if (ctx) await ctx.storageState({ path: process.env.T542_SESSAO! }).catch(() => {});
});

const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-542/editar");
const VS = [
  { larg: 1440, alt: 900, nome: "desktop" },
  { larg: 390, alt: 844, nome: "celular" },
] as const;

test("editar", async ({ browser, baseURL }) => {
  test.setTimeout(15 * 60_000);
  const sessao = process.env.T542_SESSAO!;
  ctx = await browser.newContext({ baseURL, storageState: sessao, locale: "pt-BR", timezoneId: "America/Sao_Paulo", viewport: { width: 1440, height: 900 } });
  const p: Page = await ctx.newPage();
  const pedidos: string[] = [];
  p.on("request", (r) => {
    if (r.url().includes("/api/importacoes/")) pedidos.push(`${r.method()} ${r.url().replace(/.*\/api/, "/api")}`);
  });

  const abrir = async () => {
    await p.goto("/veiculos/importar");
    await p.getByRole("heading", { name: /Importar veículos/ }).first().waitFor({ timeout: 120_000 });
    await p.waitForLoadState("networkidle");
    await ctx.storageState({ path: sessao });
  };
  const limpar = async () => {
    for (let i = 0; i < 20; i++) {
      await p.waitForTimeout(2000);
      if (await p.getByText("Arraste a planilha aqui").locator("visible=true").count()) return;
      const trocar = p.getByRole("button", { name: "Trocar" }).locator("visible=true");
      if (await trocar.count()) await trocar.first().click({ force: true });
    }
  };
  const enviar = async () => {
    await p.locator("input[type=file]").first().setInputFiles(process.env.T542_LOTE!);
    await p.getByRole("button", { name: "Trocar" }).first().waitFor({ timeout: 120_000 });
    await p.getByText(/Todas · \d+|Corrigir \d+ linha|Prontas · \d+/).locator("visible=true").first().waitFor({ timeout: 120_000 });
    await p.waitForLoadState("networkidle");
  };
  const tirar = async (v: string, nome: string, inteira = true) => {
    await p.waitForTimeout(700);
    await p.screenshot({ path: path.join(PASTA, `app-${nome}-${v}.png`), fullPage: inteira });
  };

  // ---- Desktop: foco, pedidos e rolagem no navegador de verdade.
  await p.setViewportSize({ width: 1440, height: 900 });
  await abrir();
  await limpar();
  await enviar();
  await tirar("desktop", "conferir-editavel-conferida");

  const placa = p.getByLabel("Corrigir placa da linha 5").locator("visible=true");
  await placa.scrollIntoViewIfNeeded();
  const rolagem = await p.evaluate(() => window.scrollY);
  const antes = pedidos.length;
  await placa.click();
  await placa.fill("");
  await p.keyboard.type("TST1B05", { delay: 60 });
  // Acabou de digitar: ainda não foi nada à API, e a linha mostra só "Salvando…".
  expect(pedidos.slice(antes), "nenhum pedido enquanto digita").toEqual([]);
  await p.getByText("Salvando…").locator("visible=true").first().waitFor({ timeout: 5_000 });
  expect(await p.locator("input[aria-label=\"Corrigir placa da linha 5\"]").locator("visible=true").evaluate((el) => el.className.includes("border-critical")), "sem cor de erro enquanto digita").toBe(false);
  await tirar("desktop", "conferir-editavel-digitando");
  // Parou por ~1 s: salva sozinho, sem sair do campo, sem perder foco, cursor nem rolagem, e sem refazer a tabela.
  await p.getByText("Salvo", { exact: true }).locator("visible=true").first().waitFor({ timeout: 15_000 });
  const salvou = pedidos.slice(antes);
  expect(salvou.filter((x) => x.startsWith("PATCH")).length, "um único PATCH, sozinho").toBe(1);
  expect(salvou.filter((x) => /\/linhas\/(\?|$)/.test(x)).length, "a tabela não é refeita").toBe(0);
  expect(await p.evaluate(() => document.activeElement?.getAttribute("aria-label"))).toBe("Corrigir placa da linha 5");
  expect(await placa.inputValue()).toBe("TST1B05");
  expect(Math.abs((await p.evaluate(() => window.scrollY)) - rolagem)).toBeLessThan(2);
  await tirar("desktop", "conferir-editavel-salvo-sozinho");
  // A linha 5 também tinha o chassi curto: a placa certa não a deixa pronta. Sair do campo agora não manda de novo o que já foi.
  await p.keyboard.press("Tab");
  await p.getByText(/chassi sem 17/).locator("visible=true").first().waitFor({ timeout: 30_000 });
  await p.waitForTimeout(1500);
  expect(pedidos.slice(antes).filter((x) => x.startsWith("PATCH")).length).toBe(1);
  expect(await p.evaluate(() => document.activeElement?.getAttribute("aria-label"))).toBe("Corrigir chassi da linha 5");
  await tirar("desktop", "conferir-editavel-depois-de-sair");
  await p.keyboard.type("9C2KC2210PR100099", { delay: 40 });
  await p.keyboard.press("Enter");
  await p.getByText(/Prontas · 5/).locator("visible=true").first().waitFor({ timeout: 30_000 });
  expect(await p.getByRole("button", { name: /Com erro · 0/ }).count()).toBeGreaterThan(0);
  expect(await p.getByLabel("Corrigir placa da linha 5").locator("visible=true").count(), "a linha corrigida fica no lugar até trocar de filtro").toBe(1);
  await tirar("desktop", "conferir-editavel-linha-pronta-no-lugar");

  // Qualquer campo de uma linha pronta: abre "Editar" e troca a cor.
  await p.getByRole("button", { name: "Todas ·", exact: false }).first().click();
  await p.getByLabel("Editar todos os campos da linha 2", { exact: false }).locator("visible=true").first().click();
  await p.getByLabel("Cor da linha 2").locator("visible=true").first().waitFor();
  await tirar("desktop", "conferir-editavel-painel-da-linha");
  // Campo sem coluna na tabela (Renavam): erro mostra só o selo com a mensagem e o Editar, sem campo embaixo.
  const renavam = p.getByLabel("Renavam da linha 2").locator("visible=true").first();
  await renavam.click();
  await renavam.fill("123");
  await p.keyboard.press("Tab");
    await p.locator("section[aria-label=\"Conferir\"]").getByText(/11 d/).first().waitFor({ timeout: 30_000 });
  await p.getByRole("button", { name: "Fechar todos os campos da linha 2" }).locator("visible=true").first().click();
  const celulaDaSituacao = p.locator("section[aria-label=\"Conferir\"] tbody tr").filter({ hasText: /11 d/ }).first().locator("td").last();
  expect(await celulaDaSituacao.locator("input").count(), "sem campo para corrigir embaixo do selo").toBe(0);
  expect(await celulaDaSituacao.getByRole("button", { name: /Editar todos os campos/ }).count()).toBe(1);
  expect(await celulaDaSituacao.evaluate((el) => el.scrollWidth <= el.clientWidth + 1), "o selo não corta").toBe(true);
  expect(await p.locator("section[aria-label=\"Conferir\"] .overflow-x-auto").first().evaluate((el) => el.scrollWidth <= el.clientWidth + 1), "a tabela cabe no cartão, sem rolagem").toBe(true);
  await tirar("desktop", "conferir-editavel-campo-sem-coluna");

  // ---- Celular.
  await p.setViewportSize({ width: 390, height: 844 });
  await abrir();
  await limpar();
  await enviar();
  await p.getByText(/Corrigir \d+ linha|Prontas · \d+/).locator("visible=true").first().waitFor({ timeout: 60_000 });
  await tirar("celular", "conferir-editavel-conferida");
  await p.getByRole("button", { name: "Editar os campos" }).locator("visible=true").first().click();
  await tirar("celular", "conferir-editavel-campos-da-linha");
  await p.getByRole("button", { name: "Ver e editar" }).locator("visible=true").first().click();
  await p.waitForTimeout(1500);
  await tirar("celular", "conferir-editavel-prontas");
  // Celular: o mesmo erro de Renavam vira bloco em "Corrigir N linhas" com a mensagem e "Editar os campos".
  const prontas = p.locator("section[aria-label=\"Linhas prontas\"]");
  await prontas.getByRole("button", { name: "Editar os campos" }).first().click();
  const renavamCelular = prontas.getByLabel(/^Renavam da linha/).first();
  await renavamCelular.fill("123");
  await p.keyboard.press("Tab");
  await p.locator("section[aria-label=\"Corrigir linhas\"]").getByText(/11 d/).first().waitFor({ timeout: 30_000 });
  await tirar("celular", "conferir-editavel-campo-sem-coluna");

  await abrir();
  await limpar();
  await ctx.storageState({ path: sessao });
});
