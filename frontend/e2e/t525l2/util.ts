import { type Page } from "@playwright/test";
import { readFileSync, writeFileSync } from "node:fs";
export const F = "C:/Users/Jota/AppData/Local/Temp/claude/s/850907410187/scratchpad/codigo-qa.txt";
export const OUT = "C:/Users/Jota/Documents/giro-qa/tarefas/handoffs/anexos/T-525/qa2";
export const t = (s: string) => s.replace(/\n+/g, " | ");
export async function codigo(): Promise<string> {
  console.log("PEDIR_CODIGO", new Date().toISOString());
  for (let i = 0; i < 900; i++) { const s = readFileSync(F, "utf8").trim(); if (/^\d{6}$/.test(s)) { writeFileSync(F, ""); return s; } await new Promise(r => setTimeout(r, 1000)); }
  throw new Error("sem código");
}
export const corpo = async (p: Page) => t(await p.locator("body").innerText());
export const pronto = async (p: Page) => { await p.waitForLoadState("networkidle").catch(() => {}); await p.waitForTimeout(1200); };
export async function login(page: Page) {
  await page.goto("/plataforma/entrar");
  await page.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await page.getByLabel("Senha").fill("giro-dev-2026");
  const c = await codigo();
  await page.locator(".wl-otp input").first().click(); await page.keyboard.type(c);
  await page.getByRole("button", { name: /entrar no painel/i }).click();
  await page.getByText("Visão geral").first().waitFor({ timeout: 20000 });
  await pronto(page);
}
import { type Browser } from "@playwright/test";
import { existsSync } from "node:fs";
export const ESTADO = "C:/Users/Jota/AppData/Local/Temp/claude/s/850907410187/scratchpad/estado.json";
export async function entrar(browser: Browser) {
  const base = { viewport: { width: 1440, height: 900 }, locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://admin.localhost:3000" };
  if (existsSync(ESTADO)) {
    const ctx = await browser.newContext({ ...base, storageState: ESTADO });
    const page = await ctx.newPage();
    await page.goto("/");
    if (await page.getByText("Visão geral").first().waitFor({ timeout: 10000 }).then(() => true, () => false)) { console.log("SESSAO REUSADA"); return { ctx, page }; }
    await ctx.close();
  }
  const ctx = await browser.newContext(base);
  const page = await ctx.newPage();
  await login(page);
  await ctx.storageState({ path: ESTADO });
  return { ctx, page };
}
