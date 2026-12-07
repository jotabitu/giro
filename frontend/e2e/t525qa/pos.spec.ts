import { test } from "@playwright/test";
import { readFileSync, writeFileSync } from "node:fs";
const F = "C:/Users/Jota/AppData/Local/Temp/claude/s/574064408069/scratchpad/codigo-qa.txt";
const OUT = "C:/Users/Jota/Documents/giro-qa/tarefas/handoffs/anexos/T-525/qa";
const t = (s: string) => s.replace(/\n+/g, " | ");
test("auditoria depois do bloqueio", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "pt-BR", baseURL: "http://admin.localhost:3000" });
  const page = await ctx.newPage();
  await page.goto("/plataforma/entrar");
  await page.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await page.getByLabel("Senha").fill("giro-dev-2026");
  console.log("PEDIR_CODIGO");
  let c = ""; for (let i = 0; i < 900; i++) { c = readFileSync(F, "utf8").trim(); if (/^\d{6}$/.test(c)) { writeFileSync(F, ""); break; } await new Promise(r => setTimeout(r, 1000)); }
  await page.locator(".wl-otp input").first().click(); await page.keyboard.type(c);
  await page.getByRole("button", { name: /entrar no painel/i }).click();
  await page.waitForTimeout(3000);
  console.log("URL:", page.url());
  await page.goto("/plataforma/auditoria"); await page.waitForTimeout(2000);
  console.log("CARTOES:", t(await page.locator("body").innerText()).slice(0, 330).replace(/^.*Sair \| /, ""));
  await page.getByRole("button", { name: "Segurança", exact: true }).click(); await page.waitForTimeout(1500);
  console.log("SEGURANCA:", t(await page.locator("section[aria-label=Eventos]").innerText()).slice(0, 1100));
  await page.screenshot({ path: `${OUT}/auditoria-seguranca-bloqueio.png`, fullPage: true });
  await ctx.close();
});
