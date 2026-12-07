import { test } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3100";
const ARQ = "C:/Users/Jota/AppData/Local/Temp/claude/s/574064408069/scratchpad/codigo-fe.txt";

async function codigoNovo(p: import("@playwright/test").Page, desde: number): Promise<string> {
  for (;;) {
    await p.waitForTimeout(1500);
    if (existsSync(ARQ) && statSync(ARQ).mtimeMs > desde) {
      const c = readFileSync(ARQ, "utf8").replace(/\D/g, "");
      if (c.length === 6) return c;
    }
  }
}

test("entrar como suporte na Moto Rápida", async ({ browser }) => {
  test.setTimeout(20 * 60_000);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const pagina = await ctx.newPage();
  pagina.on("response", (r) => r.url().includes("acessos-suporte") && console.log("RESP", r.status()));
  await pagina.goto(`${BASE}/plataforma/entrar`);
  await pagina.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await pagina.getByLabel("Senha").fill(process.env.T525_SENHA ?? "");
  await pagina.getByLabel("Dígito 1 de 6").click();
  console.log("PRONTO PARA O CODIGO");
  await pagina.keyboard.type(await codigoNovo(pagina, Date.now()));
  await pagina.getByRole("button", { name: "Entrar no painel" }).click();
  await pagina.waitForSelector("text=Precisam de você", { timeout: 90_000 });

  await pagina.goto(`${BASE}/plataforma/empresas?busca=motorapida`);
  await pagina.getByRole("link", { name: /Abrir Moto Rápida/ }).first().click();
  await pagina.waitForSelector("text=Dados da empresa");
  await pagina.getByRole("link", { name: "Entrar como suporte" }).click();
  await pagina.waitForSelector("text=Duração do acesso");
  await pagina.locator("textarea").fill("Conferência da T-525: chamado de teste.");
  const abriu = ctx.waitForEvent("page", { timeout: 120_000 }).catch(() => null);
  await pagina.getByRole("button", { name: /Entrar por 30 min/ }).click();
  const dialogo = await pagina.getByRole("dialog").filter({ hasText: /código|2 etapas/i }).first().waitFor({ timeout: 8000 }).then(() => true).catch(() => false);
  console.log("PEDIU 2FA RECENTE:", dialogo);
  if (dialogo) {
    await pagina.waitForTimeout(800);
    await pagina.screenshot({ path: `${SAIDA}/f2-suporte-reconfirma-desktop.png` });
    console.log("PRONTO PARA O CODIGO 2");
    const c2 = await codigoNovo(pagina, Date.now());
    await pagina.getByLabel("Dígito 1 de 6").click();
    await pagina.keyboard.type(c2);
    await pagina.getByRole("button", { name: "Confirmar" }).click();
  }
  const aba = await abriu;
  console.log("ABA NOVA:", aba ? "abriu" : "não abriu");
  await pagina.waitForSelector("text=Acesso aberto", { timeout: 30_000 }).catch(() => {});
  await pagina.screenshot({ path: `${SAIDA}/f2-suporte-aberto-desktop.png` });
  console.log("TELA:", (await pagina.locator("main").innerText()).replace(/\n+/g, " | ").slice(0, 400));
});
