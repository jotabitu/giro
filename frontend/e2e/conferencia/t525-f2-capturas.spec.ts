import { test } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3100";
const ARQUIVO_DO_CODIGO = "C:/Users/Jota/AppData/Local/Temp/claude/s/574064408069/scratchpad/codigo-fe.txt";

/** Espera o Orquestrador gravar um código novo (arquivo mais novo que `desde`) e devolve só os dígitos. */
async function codigoNovo(pagina: import("@playwright/test").Page, desde: number): Promise<string> {
  for (;;) {
    await pagina.waitForTimeout(1500);
    if (existsSync(ARQUIVO_DO_CODIGO) && statSync(ARQUIVO_DO_CODIGO).mtimeMs > desde) {
      const c = readFileSync(ARQUIVO_DO_CODIGO, "utf8").replace(/\D/g, "");
      if (c.length === 6) return c;
    }
  }
}

test("telas do painel, desktop e celular", async ({ browser }) => {
  test.setTimeout(20 * 60_000);
  const pagina = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  pagina.on("response", (r) => r.url().includes("/api/") && !r.url().includes("ambiente") && console.log("RESP", r.status(), r.url().replace(BASE, "")));
  pagina.on("framenavigated", (f) => f === pagina.mainFrame() && console.log("NAV", f.url()));
  // Aquece as rotas do Next de dev (a 1ª visita compila) antes de gastar um código de 2 etapas.
  for (const r of ["/plataforma", "/plataforma/empresas", "/plataforma/empresas/12", "/plataforma/empresas/12/suporte", "/plataforma/auditoria"]) {
    await pagina.goto(`${BASE}${r}`);
    await pagina.waitForURL(/\/plataforma\/entrar/,{ timeout: 90_000 });
  }
  await pagina.goto(`${BASE}/plataforma/entrar`);
  await pagina.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await pagina.getByLabel("Senha").fill(process.env.T525_SENHA ?? "");
  await pagina.getByLabel("Dígito 1 de 6").click();
  console.log("PRONTO PARA O CODIGO");
  await pagina.keyboard.type(await codigoNovo(pagina, Date.now()));
  await pagina.getByRole("button", { name: "Entrar no painel" }).click();
  await pagina.waitForURL(`${BASE}/plataforma`, { timeout: 40_000, waitUntil: "commit" });
  await pagina.waitForSelector("text=Precisam de você", { timeout: 90_000 });

  for (const [nome, largura, altura] of [["desktop", 1440, 900], ["celular", 390, 844]] as const) {
    await pagina.setViewportSize({ width: largura, height: altura });
    await pagina.goto(`${BASE}/plataforma`);
    await pagina.waitForSelector("text=Precisam de você");
    await pagina.waitForTimeout(800);
    await pagina.screenshot({ path: `${SAIDA}/f2-visao-geral-${nome}.png`, fullPage: true });
    console.log(`visao-geral ${nome}:`, (await pagina.locator("main").innerText()).replace(/\n+/g, " | ").slice(0, 700));

    await pagina.goto(`${BASE}/plataforma/empresas`);
    await pagina.waitForSelector("text=assinantes");
    await pagina.waitForTimeout(800);
    await pagina.screenshot({ path: `${SAIDA}/f2-empresas-${nome}.png`, fullPage: true });

    await pagina.getByRole("link", { name: /Abrir Moto Rápida/ }).first().click();
    await pagina.waitForSelector("text=Dados da empresa");
    await pagina.waitForTimeout(800);
    await pagina.screenshot({ path: `${SAIDA}/f2-empresa-detalhe-${nome}.png`, fullPage: true });
    const detalhe = pagina.url();

    await pagina.goto(`${detalhe}/suporte`);
    await pagina.waitForSelector("text=Duração do acesso");
    await pagina.waitForTimeout(500);
    await pagina.screenshot({ path: `${SAIDA}/f2-suporte-acesso-${nome}.png`, fullPage: true });

    await pagina.goto(`${BASE}/plataforma/auditoria`);
    await pagina.waitForSelector("text=Os registros não podem");
    await pagina.waitForTimeout(800);
    await pagina.screenshot({ path: `${SAIDA}/f2-auditoria-${nome}.png`, fullPage: true });
  }
});
