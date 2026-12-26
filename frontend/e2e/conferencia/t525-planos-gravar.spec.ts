import { test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";
const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3000";
const ARQ = "C:/Users/Jota/AppData/Local/Temp/claude/f6b9e92c16d7df0e/e8e458a1-4eb9-4600-8c56-0184172b9655/scratchpad/codigo-l2c.txt";
const ESTADO = "C:/Users/Jota/AppData/Local/Temp/claude/s/958774483870/scratchpad/estado-dono.json";
const foto = (p: Page, n: string) => p.screenshot({ path: `${SAIDA}/${n}.png`, fullPage: true });
const texto = async (p: Page) => (await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 900);
async function passo(n: string, f: () => Promise<void>, p: Page) {
  try { await f(); console.log("OK", n); } catch (e) { console.log("FALHOU", n, String(e).split("\n")[0]); await foto(p, `gravar-ERRO-${n}`).catch(() => {}); }
}
test("planos: duplicar e salvar", async ({ browser }) => {
  test.setTimeout(8 * 60_000);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const p = await ctx.newPage();
  const desde = Date.now() - 120_000;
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
  await ctx.storageState({ path: ESTADO });
  await p.getByRole("link", { name: "Planos e preços" }).first().click();
  await p.waitForSelector("text=Novo plano");
  await p.waitForTimeout(1500);
  await passo("duplicar", async () => {
    await p.getByRole("link", { name: /Duplicar/ }).nth(1).click();
    await p.waitForSelector("text=Criar plano");
    await p.waitForTimeout(800);
    await foto(p, "planos-duplicar-1440");
    console.log(await texto(p));
    await p.getByLabel("Nome", { exact: true }).fill("Profissional Plus");
    await p.getByRole("button", { name: "Criar plano" }).click();
    await p.waitForSelector("text=Profissional Plus", { timeout: 20_000 });
    await p.waitForTimeout(1500);
    await foto(p, "planos-duplicado-criado-1440");
  }, p);
  await passo("salvar", async () => {
    await p.getByRole("link", { name: /Editar/ }).nth(3).click();
    await p.waitForSelector("text=Meses cobrados no anual");
    await p.getByLabel("Preço mensal").fill("17000");
    await p.getByLabel("Preço mensal").blur();
    await foto(p, "planos-editar-preco-1440");
    await p.getByRole("button", { name: "Salvar plano" }).click();
    await p.waitForSelector("text=Profissional Plus", { timeout: 20_000 });
    await p.waitForTimeout(1500);
    await foto(p, "planos-salvo-1440");
    console.log(await texto(p));
  }, p);
  await ctx.storageState({ path: ESTADO });
});
