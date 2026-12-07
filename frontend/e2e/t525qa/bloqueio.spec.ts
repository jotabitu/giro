import { test, type Page } from "@playwright/test";
import { readFileSync, writeFileSync } from "node:fs";
const F = "C:/Users/Jota/AppData/Local/Temp/claude/s/574064408069/scratchpad/codigo-qa.txt";
const OUT = "C:/Users/Jota/Documents/giro-qa/tarefas/handoffs/anexos/T-525/qa";
const t = (s: string) => s.replace(/\n+/g, " | ");
async function codigo(): Promise<string> {
  console.log("PEDIR_CODIGO");
  for (let i = 0; i < 900; i++) { const s = readFileSync(F, "utf8").trim(); if (/^\d{6}$/.test(s)) { writeFileSync(F, ""); return s; } await new Promise(r => setTimeout(r, 1000)); }
  throw new Error("sem código");
}
async function tentar(page: Page, cod: string) {
  await page.goto("/plataforma/entrar");
  await page.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await page.getByLabel("Senha").fill("giro-dev-2026");
  await page.locator(".wl-otp input").first().click(); await page.keyboard.type(cod);
  await page.getByRole("button", { name: /entrar no painel/i }).click();
  await page.waitForTimeout(2500);
  return t(await page.locator("body").innerText()).replace(/^.*?Use o e-mail da equipe e o código de 2 etapas\. \| /, "").slice(0, 400);
}
test("celular: login", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: "pt-BR", baseURL: "http://admin.localhost:3000" });
  const page = await ctx.newPage();
  await page.goto("/plataforma/entrar"); await page.waitForTimeout(1500);
  await page.screenshot({ path: `${OUT}/login-celular.png`, fullPage: true });
  console.log("CEL overflow-x:", await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1));
  await page.getByRole("button", { name: /perdi o acesso/i }).click(); await page.waitForTimeout(800);
  await page.screenshot({ path: `${OUT}/login-recuperar-celular.png`, fullPage: true });
  console.log("RECUPERAR:", t(await page.locator("body").innerText()).slice(-420));
  await ctx.close();
});
test("bloqueio PLT-08", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "pt-BR", baseURL: "http://admin.localhost:3000" });
  const page = await ctx.newPage();
  for (const [i, c] of ["111111", "222222", "333333"].entries()) console.log(`ERRO ${i + 1}:`, await tentar(page, c));
  await page.screenshot({ path: `${OUT}/login-bloqueado-desktop.png`, fullPage: true });
  const real = await codigo();
  console.log("COM CODIGO CERTO DURANTE O BLOQUEIO (painel):", await tentar(page, real));
  console.log("URL:", page.url());
  const admin = await browser.newContext({ locale: "pt-BR", baseURL: "http://localhost:8000" });
  const pa = await admin.newPage();
  await pa.goto("/admin/login/"); await pa.fill("#id_username", "dono@giro.example"); await pa.fill("#id_password", "giro-dev-2026"); await pa.fill("#id_otp_token", real);
  await pa.click("input[type=submit]"); await pa.waitForLoadState("networkidle");
  console.log("ADMIN BLOQUEADO:", t(await pa.locator("body").innerText()).slice(0, 400), pa.url());
  await pa.screenshot({ path: `${OUT}/admin-login-bloqueado.png` });
  await ctx.close(); await admin.close();
});
