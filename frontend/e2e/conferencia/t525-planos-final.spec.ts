import { test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

// Conferência manual dos CA-525-28 a 35 na stack do orquestrador. Não entra no PR. Só por clique.
const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3000";
const ARQ = "C:/Users/Jota/AppData/Local/Temp/claude/f6b9e92c16d7df0e/e8e458a1-4eb9-4600-8c56-0184172b9655/scratchpad/codigo-l2c.txt";
const foto = (p: Page, n: string) => p.screenshot({ path: `${SAIDA}/${n}.png`, fullPage: true });
async function passo(n: string, f: () => Promise<void>, p: Page) {
  try { await f(); console.log("OK", n); } catch (e) { console.log("FALHOU", n, String(e).split("\n")[0]); await foto(p, `planos-ERRO-${n}`).catch(() => {}); }
}

test("planos: lista, novo, editar, em 1440 e 390", async ({ browser }) => {
  test.setTimeout(10 * 60_000);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const p = await ctx.newPage();
  const desde = Date.now();
  console.log("PRONTO PARA O CODIGO", new Date().toTimeString().slice(0, 8));
  let codigo = "";
  while (!codigo) {
    await p.waitForTimeout(1000);
    if (existsSync(ARQ) && statSync(ARQ).mtimeMs > desde) { const c = readFileSync(ARQ, "utf8").replace(/\D/g, ""); if (c.length === 6) codigo = c; }
  }
  await p.goto(`${BASE}/entrar`);
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  await p.getByLabel("Dígito 1 de 6").click();
  await p.keyboard.type(codigo);
  await p.getByRole("button", { name: "Entrar no painel" }).click();
  await p.waitForSelector("text=Precisam de você", { timeout: 60_000 });
  console.log("LOGIN OK");
  await passo("lista", async () => {
    await p.getByRole("link", { name: "Planos e preços" }).first().click();
    await p.waitForSelector("text=Profissional");
    await foto(p, "planos-lista-1440");
    console.log((await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 1800));
  }, p);
  await passo("novo", async () => {
    await p.getByRole("link", { name: /Novo plano/ }).first().click();
    await p.waitForSelector("text=Criar plano");
    await foto(p, "planos-novo-1440");
    await p.getByRole("link", { name: /Cancelar|Voltar/ }).first().click();
    await p.waitForSelector("text=Profissional");
  }, p);
  await passo("editar", async () => {
    await p.getByRole("link", { name: /Editar/ }).nth(1).click();
    await p.waitForSelector("text=Meses cobrados no anual");
    await foto(p, "planos-editar-1440");
    console.log((await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 2200));
  }, p);
  await passo("celular", async () => {
    await p.setViewportSize({ width: 390, height: 844 });
    await foto(p, "planos-editar-390");
    await p.goBack();
    await p.waitForSelector("text=Profissional");
    await foto(p, "planos-lista-390");
  }, p);
  await ctx.storageState({ path: "../../playwright-estado-planos.json" }).catch(() => {});
});
