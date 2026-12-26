// Temporário (T-523): capturas 1440 e 390 com a sessão guardada. Não entra no commit.
import path from "node:path";
import { existsSync, readFileSync } from "node:fs";
import { SENHA } from "../suporte/tela";
import { expect, test, type Page } from "@playwright/test";

const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-523/frontend");
const VS = [
  { larg: 1440, alt: 900, nome: "desktop", movel: false },
  { larg: 390, alt: 844, nome: "celular", movel: true },
];

test("capturas", async ({ browser, baseURL }) => {
  test.setTimeout(30 * 60_000);
  const sessao = process.env.T523_SESSAO!;
  const ctx = await browser.newContext({ baseURL, storageState: sessao, locale: "pt-BR", timezoneId: "America/Sao_Paulo", viewport: { width: 1440, height: 900 } });
  const p: Page = await ctx.newPage();

  for (const v of VS.filter((x) => !process.env.T523_SO || x.nome === process.env.T523_SO)) {
    await p.setViewportSize({ width: v.larg, height: v.alt });
    const ir = async (rota: string, texto: string | RegExp) => {
      await p.goto(rota);
      await p.waitForLoadState("networkidle");
      await ctx.storageState({ path: sessao });
      await p.getByText(texto).locator("visible=true").first().waitFor({ timeout: 60_000 });
      await p.waitForLoadState("networkidle");
      await ctx.storageState({ path: sessao });
    };
    const tirar = async (nome: string, inteira = true) => {
      await p.waitForTimeout(500);
      await p.screenshot({ path: path.join(PASTA, `app-${nome}-${v.nome}.png`), fullPage: inteira });
    };
    const chave = () => p.getByRole("switch", { name: "Locação com intenção de compra" });

    await ir("/vendas", "VEN-0008 · LOC-2866");
    await tirar("vendas");
    await ir("/vendas/8", "Tipo de contrato");
    await tirar("venda-da-locacao");
    await ir("/locacoes/52", "Pagamentos");
    await tirar("ficha-da-locacao");
    await ir("/vendas/nova", "Modalidade");
    await p.getByRole("button", { name: "Cliente: escolher" }).click();
    await p.getByRole("dialog").getByPlaceholder("Nome, CPF ou telefone").fill("Lucas Ferreira");
    await p.getByRole("dialog").getByRole("button", { name: /Lucas Ferreira/ }).click();
    await tirar("nova-venda-modalidade");
    await p.getByRole("radio", { name: /Locação com intenção de compra/ }).click();
    await p.waitForURL(/\/locacoes\/nova\?tipo=intencao_compra&cliente=7/);
    await p.getByText("Plano de compra").first().waitFor();
    await p.waitForTimeout(1500);
    await tirar("nova-locacao-pela-modalidade");
    await ir("/admin/configuracoes", "Modelos de contrato");
    await tirar("configuracoes");
    await ir("/admin/regras-de-negocio", "Locação com intenção de compra");
    await tirar("regras-ligada");
    await chave().click();
    await p.getByRole("dialog").waitFor();
    await tirar("regras-confirmacao", false);
    try {
      await p.getByRole("dialog").getByRole("button", { name: "Desligar", exact: true }).click();
      await p.getByText("Locação com intenção de compra desligada.").waitFor();
      await tirar("regras-desligada");
      await ir("/vendas/nova", "Veículo e cliente");
      await tirar("nova-venda-sem-modalidade");
      await ir("/locacoes/nova", "Comum");
      await tirar("nova-locacao-desligada");
      await ir("/veiculos/86/precos", /Regras d/);
      await tirar("precos-desligada");
    } finally {
      await ir("/admin/regras-de-negocio", "Locação com intenção de compra");
      if ((await chave().getAttribute("aria-checked")) === "false") {
        await chave().click();
        await p.getByText("Locação com intenção de compra ligada.").waitFor();
        await tirar("regras-religada");
      }
      await ctx.storageState({ path: sessao });
    }
  }
});
