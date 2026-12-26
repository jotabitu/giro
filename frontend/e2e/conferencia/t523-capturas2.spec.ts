// Temporário (T-523): segunda rodada de capturas, depois do #757. Não entra no commit.
import path from "node:path";
import { expect, test } from "@playwright/test";

const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-523/frontend");

test("capturas 2", async ({ browser, baseURL }) => {
  test.setTimeout(8 * 60_000);
  const sessao = process.env.T523_SESSAO!;
  const ctx = await browser.newContext({ baseURL, storageState: sessao, locale: "pt-BR", timezoneId: "America/Sao_Paulo" });
  const p = await ctx.newPage();
  const visivel = (t: string | RegExp) => p.getByText(t).locator("visible=true").first();
  const esperar = async (t: string | RegExp) => {
    await p.waitForLoadState("networkidle");
    await ctx.storageState({ path: sessao });
    await visivel(t).waitFor({ timeout: 90_000 });
    await p.waitForLoadState("networkidle");
    await ctx.storageState({ path: sessao });
  };
  for (const [nome, width, height] of [["desktop", 1440, 900], ["celular", 390, 844]] as const) {
    await p.setViewportSize({ width, height });
    const tirar = async (n: string, inteira = true) => {
      await p.waitForTimeout(600);
      await p.screenshot({ path: path.join(PASTA, `app-${n}-${nome}.png`), fullPage: inteira });
    };
    for (const [rota, texto, arquivo] of [
      ["/locacoes/52", "VEN-0008", "ficha-da-locacao"],
    ] as const) {
      await p.goto(rota);
      await esperar(texto);
      await tirar(arquivo);
    }
  }
  await ctx.close();
});
