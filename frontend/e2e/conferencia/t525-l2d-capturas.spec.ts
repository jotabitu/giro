import { test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

// Conferência manual do #823 (Cobrança e Cancelamentos, CA-525-22 a 27). Não entra no PR.
const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3000";
const ARQUIVO_DO_CODIGO = "C:/Users/Jota/AppData/Local/Temp/claude/f6b9e92c16d7df0e/e8e458a1-4eb9-4600-8c56-0184172b9655/scratchpad/codigo-l2c.txt";
const REFS = "file:///C:/Users/Jota/Documents/giro-frontend/docs/telas/html";

async function codigoNovo(pagina: Page, desde: number): Promise<string> {
  for (;;) {
    await pagina.waitForTimeout(1500);
    if (existsSync(ARQUIVO_DO_CODIGO) && statSync(ARQUIVO_DO_CODIGO).mtimeMs > desde) {
      const c = readFileSync(ARQUIVO_DO_CODIGO, "utf8").replace(/\D/g, "");
      if (c.length === 6) return c;
    }
  }
}
async function ir(p: Page, caminho: string) {
  const ok = await p.evaluate((c) => {
    const r = (window as unknown as { next?: { router?: { push: (u: string) => void } } }).next?.router;
    if (!r) return false;
    r.push(c);
    return true;
  }, caminho);
  if (!ok) throw new Error("window.next.router indisponível");
  await p.waitForURL(`${BASE}${caminho}`, { timeout: 30_000 });
}
const foto = (p: Page, nome: string) => p.screenshot({ path: `${SAIDA}/${nome}.png`, fullPage: !/fatura|cobrar|lote/.test(nome) || /celular/.test(nome) === false && false });
const texto = async (p: Page) => (await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 1400);
async function passo(nome: string, f: () => Promise<void>, p: Page) {
  try {
    await f();
    console.log("OK", nome);
  } catch (e) {
    console.log("FALHOU", nome, String(e).split("\n")[0]);
    await foto(p, `l2c-ERRO-${nome}`).catch(() => {});
  }
}

test("fatura paga de setembro", async ({ browser }) => {
  test.setTimeout(10 * 60_000);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  await p.goto(`${BASE}/entrar`);
  await p.waitForURL(/\/entrar/, { timeout: 120_000 });
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  await p.getByLabel("Dígito 1 de 6").click();
  console.log("PRONTO PARA O CODIGO (login)", ARQUIVO_DO_CODIGO);
  await p.keyboard.type(await codigoNovo(p, Date.now()));
  await p.getByRole("button", { name: "Entrar no painel" }).click();
  await p.waitForSelector("text=Precisam de você", { timeout: 120_000 });
  await passo("setembro", async () => {
    await ir(p, "/cobranca?mes=2026-09");
    await p.waitForSelector("text=Pedalada", { timeout: 90_000 });
    await p.waitForTimeout(800);
    console.log("SETEMBRO:", await texto(p));
    await foto(p, "l2d-cobranca-setembro-desktop");
    await p.locator("tr", { hasText: "Pedalada" }).getByRole("link", { name: /Recibo|Ver/ }).click();
    await p.waitForSelector("dialog[open]", { timeout: 90_000 });
    await p.waitForTimeout(1200);
    console.log("FATURA:", (await p.locator("dialog[open]").innerText()).replace(/\s+/g, " "));
    await foto(p, "l2d-fatura-paga-desktop");
  }, p);
});
