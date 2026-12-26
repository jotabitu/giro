// Temporário (T-542): referência e página nos dois tamanhos, contra a API real. Não entra no commit.
import path from "node:path";
import { pathToFileURL } from "node:url";
import { test, type Page } from "@playwright/test";

const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-542");
const VS = [
  { larg: 1440, alt: 900, nome: "desktop", sufixo: "Desktop" },
  { larg: 390, alt: 844, nome: "celular", sufixo: "Mobile" },
] as const;
const PLANILHA = { veiculos: process.env.T542_VEICULOS!, clientes: process.env.T542_CLIENTES! };

test("referencias", async ({ browser }) => {
  test.skip(!process.env.T542_REFS, "só quando pedir");
  for (const tela of ["Importar-Veiculos", "Importar-Clientes", "Onboarding-Importar", "Onboarding-Importar-Clientes"])
    for (const v of VS) {
      const ctx = await browser.newContext({ viewport: { width: v.larg, height: v.alt } });
      const p = await ctx.newPage();
      await p.goto(pathToFileURL(path.resolve(process.cwd(), `../docs/telas/html/${tela}-${v.sufixo}.dc.html`)).href);
      await p.waitForTimeout(1500);
      await p.screenshot({ path: path.join(PASTA, `ref-${tela.toLowerCase()}-${v.nome}.png`), fullPage: true });
      await ctx.close();
    }
});

test("paginas", async ({ browser, baseURL }) => {
  test.setTimeout(15 * 60_000);
  const sessao = process.env.T542_SESSAO!;
  const ctx = await browser.newContext({ baseURL, storageState: sessao, locale: "pt-BR", timezoneId: "America/Sao_Paulo", viewport: { width: 1440, height: 900 } });
  const p: Page = await ctx.newPage();
  for (const v of VS) {
    await p.setViewportSize({ width: v.larg, height: v.alt });
    const tirar = async (nome: string, inteira = true) => {
      await p.waitForTimeout(700);
      await p.screenshot({ path: path.join(PASTA, `app-${nome}-${v.nome}.png`), fullPage: inteira });
    };
    const abrir = async (rota: string, texto: RegExp | string, papel: "heading" | "tab" | "link" = "heading") => {
      await p.goto(rota);
      await p.getByRole(papel, { name: texto }).first().waitFor({ timeout: 120_000 });
      await p.waitForLoadState("networkidle");
      await ctx.storageState({ path: sessao });
    };
    /** Cancela a planilha enviada (Trocar) para voltar ao estado vazio. */
    const limpar = async () => {
      // Sobras de rodadas anteriores: cancela uma por vez até sobrar só a área de envio.
      for (let i = 0; i < 20; i++) {
        await p.waitForTimeout(2000);
        if (await p.getByText("Arraste a planilha aqui").locator("visible=true").count()) break;
        const trocar = p.getByRole("button", { name: "Trocar" }).locator("visible=true");
        if (await trocar.count()) await trocar.first().click();
      }
      await p.getByText("Arraste a planilha aqui").locator("visible=true").first().waitFor({ timeout: 30_000 });
      await p.waitForLoadState("networkidle");
    };
    const enviar = async (tipo: "veiculos" | "clientes") => {
      await p.locator("input[type=file]").first().setInputFiles(PLANILHA[tipo]);
      await p.getByRole("button", { name: "Trocar" }).first().waitFor({ timeout: 120_000 });
      await p.getByText(/Todas · \d+|Corrigir \d+ linha|Para ver · \d+/).locator("visible=true").first().waitFor({ timeout: 120_000 });
      await p.waitForLoadState("networkidle");
    };

    // Botões de entrada (IMP-09), só o topo da tela.
    await abrir("/veiculos", /Veículos/);
    await p.getByRole("link", { name: "Importar veículos" }).first().waitFor({ timeout: 60_000 });
    await tirar("botao-frota", false);
    await abrir("/clientes", /Clientes/);
    await p.getByRole("link", { name: "Importar clientes" }).first().waitFor({ timeout: 60_000 });
    await tirar("botao-clientes", false);
    await abrir("/veiculos/novo", /Cadastrar veículo|Novo veículo/);
    // No celular a referência do Veículo-Novo não tem o botão.
    if (v.nome === "desktop") await p.getByRole("link", { name: "Importar planilha" }).first().waitFor({ timeout: 60_000 });
    await tirar("botao-veiculo-novo", false);

    for (const tipo of ["veiculos", "clientes"] as const) {
      await abrir(`/${tipo}/importar`, tipo === "veiculos" ? /Importar veículos/ : /Importar clientes/);
      await limpar();
      await tirar(`importar-${tipo}-vazia`);
      await enviar(tipo);
      await tirar(`importar-${tipo}-conferida`);
      await limpar();
    }

    // Assistente: sem importação, depois com planilha enviada em cada aba.
    await abrir("/implantacao/importar", /Veículos/, "tab");
    await limpar();
    await tirar("onboarding-veiculos-vazio");
    await enviar("veiculos");
    await tirar("onboarding-veiculos");
    await limpar();
    await p.getByRole("tab", { name: /Clientes/ }).click();
    await p.waitForLoadState("networkidle");
    await tirar("onboarding-clientes-vazio");
    await enviar("clientes");
    await tirar("onboarding-clientes");
    await limpar();
  }
  await ctx.storageState({ path: sessao });
});
