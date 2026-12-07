// Temporário (T-503 1c): capturas da tela Vendas com a sessão guardada. Não entra no commit.
import path from "node:path";
import { test } from "@playwright/test";

const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-503/frontend");

test("capturas T-503", async ({ browser, baseURL }) => {
  test.setTimeout(8 * 60_000);
  const sessao = process.env.T503_SESSAO!;
  const ctx = await browser.newContext({ baseURL, storageState: sessao, locale: "pt-BR", timezoneId: "America/Sao_Paulo" });
  const p = await ctx.newPage();
  const metaDaBruna = async (valor: string) => {
    await p.setViewportSize({ width: 1440, height: 900 });
    await p.goto("/vendas");
    await p.getByRole("button", { name: "Definir metas" }).locator("visible=true").first().click();
    await p.getByLabel("Bruna Alves").fill(valor);
    await p.getByRole("button", { name: "Salvar metas" }).click();
    await p.getByRole("dialog").waitFor({ state: "hidden" });
    await p.waitForLoadState("networkidle");
  };
  try {
    // Sem meta (a base local), depois com a meta de R$ 50.000 do caso, que é tirada no fim.
    await p.setViewportSize({ width: 1440, height: 900 });
    await metaDaBruna("5000000");
    for (const [nome, width, height] of [["desktop", 1440, 900], ["celular", 390, 844]] as const) {
      await p.setViewportSize({ width, height });
      await p.goto("/vendas");
      await p.getByText("Vendido em outubro").locator("visible=true").first().waitFor({ timeout: 120_000 });
      await p.waitForLoadState("networkidle");
      await p.getByText("Carregando as vendas").first().waitFor({ state: "hidden" });
      await p.waitForTimeout(800);
      await p.screenshot({ path: path.join(PASTA, `app-vendas-${nome}.png`), fullPage: true });
      await p.getByRole("button", { name: "Definir metas" }).locator("visible=true").first().click();
      await p.getByRole("dialog").getByText("Bruna Alves").waitFor();
      await p.waitForTimeout(800);
      await p.screenshot({ path: path.join(PASTA, `app-metas-${nome}.png`) });
      await p.getByRole("button", { name: "Cancelar" }).click();
      console.log(nome, await p.locator("main").innerText().then((t) => t.slice(0, 600)));
    }
    // A busca: "lucas" deixa só as vendas dele (nome do cliente).
    await p.setViewportSize({ width: 1440, height: 900 });
    await p.goto("/vendas");
    await p.getByPlaceholder("Cliente, veículo ou número").fill("lucas");
    await p.getByText("Tales Gondim").locator("visible=true").first().waitFor({ state: "hidden", timeout: 20_000 });
    await p.waitForLoadState("networkidle");
    await p.screenshot({ path: path.join(PASTA, "app-busca-desktop.png"), fullPage: true });
    await metaDaBruna("");
  } finally {
    await ctx.storageState({ path: sessao });
    await ctx.close();
  }
});
