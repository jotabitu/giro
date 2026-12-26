import { test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
const SAIDA = "../tarefas/handoffs/anexos/T-538";
const ARQ = "C:/Users/Jota/AppData/Local/Temp/claude/f6b9e92c16d7df0e/e8e458a1-4eb9-4600-8c56-0184172b9655/scratchpad/codigo-l2c.txt";
const foto = (p: Page, n: string) => p.screenshot({ path: `${SAIDA}/${n}.png`, fullPage: true });
async function passo(n: string, f: () => Promise<void>, p: Page) {
  try { await f(); console.log("OK", n); } catch (e) { console.log("FALHOU", n, String(e).split("\n")[0]); await foto(p, `perfil-ERRO-${n}`).catch(() => {}); }
}
test("meu perfil", async ({ browser }) => {
  test.setTimeout(8 * 60_000);
  const ctx = await browser.newContext({ storageState: "C:/Users/Jota/AppData/Local/Temp/claude/s/958774483870/scratchpad/estado-mariana.json", viewport: { width: 1440, height: 1000 } });
  const p = await ctx.newPage();
  const erros: string[] = [];
  p.on("console", (m) => { if (m.type() === "error") erros.push(m.text().slice(0, 3000)); });
  p.on("pageerror", (e) => erros.push("PAGEERROR " + String(e).slice(0, 3000)));
  await p.goto("http://motorapida.localhost:3000/inicio");
  await p.waitForSelector("nav", { timeout: 60_000 });
  await p.waitForTimeout(2000);
  await passo("abrir", async () => {
    await p.getByRole("link", { name: /Mariana/ }).first().click();
    await p.waitForURL(/\/perfil/);
    await p.waitForTimeout(2500);
    await foto(p, "perfil-claro-1440");
    console.log((await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 2500));
  }, p);
  await passo("sino", async () => {
    await p.getByRole("button", { name: /avisos|notifica/i }).first().click();
    await p.waitForTimeout(1500);
    await p.screenshot({ path: `${SAIDA}/sino-claro-1440.png` });
    await p.keyboard.press("Escape");
  }, p);
  await passo("escuro", async () => {
    await p.getByText("Escuro", { exact: true }).click();
    await p.waitForTimeout(1500);
    await foto(p, "perfil-escuro-1440");
    await p.getByRole("button", { name: /avisos|notifica/i }).first().click();
    await p.waitForTimeout(1000);
    await p.screenshot({ path: `${SAIDA}/sino-escuro-1440.png` });
    await p.keyboard.press("Escape");
  }, p);
  await passo("celular", async () => {
    await p.setViewportSize({ width: 390, height: 844 });
    await p.waitForTimeout(1200);
    await foto(p, "perfil-escuro-390");
    await p.getByText("Claro", { exact: true }).click();
    await p.waitForTimeout(1200);
    await foto(p, "perfil-claro-390");
    await p.getByRole("button", { name: /avisos|notifica/i }).first().click();
    await p.waitForTimeout(1200);
    await p.screenshot({ path: `${SAIDA}/sino-claro-390.png` });
  }, p);
  console.log("CONSOLE", JSON.stringify(erros, null, 1));
  await ctx.storageState({ path: "C:/Users/Jota/AppData/Local/Temp/claude/s/958774483870/scratchpad/estado-mariana.json" });
});
