// T-539 (QA): "Sair da conta" na tela (Dono, 1440), e o aviso do bloqueio pelo Django Admin lido pelo sino do Dono.
import { test, expect } from "@playwright/test";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
const SP = process.env.QA_SP!;
const OUT = "C:/Users/bituj/Documents/giro-qa/tarefas/handoffs/anexos/T-539";
const ARQ = `${SP}/codigo-dono-ui.txt`;
const t = (s: string) => s.replace(/\n+/g, " | ");
async function codigo() {
  console.log("PEDIR_CODIGO dono-sair", new Date().toISOString());
  for (let i = 0; i < 900; i++) { if (existsSync(ARQ)) { const s = readFileSync(ARQ, "utf8").trim(); if (/^[0-9]{6}$/.test(s)) { writeFileSync(ARQ, ""); return s; } } await new Promise((r) => setTimeout(r, 1000)); }
  throw new Error("sem código");
}
test("sair da conta e aviso do admin", async ({ browser }) => {
  test.setTimeout(10 * 60_000);
  const ctx = await browser.newContext({ locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://admin.localhost:3000", viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  const respostas: string[] = [];
  p.on("response", (r) => { if (/auth\/(sair|encerrar)|sessoes/.test(r.url()) && r.request().method() !== "GET") respostas.push(`${r.status()} ${r.request().method()} ${r.url().replace(/^.*\/api/, "/api")}`); });
  await p.goto("/plataforma/entrar");
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example"); await p.getByLabel("Senha").fill("giro-dev-2026");
  const c = await codigo();
  await p.locator(".wl-otp input").first().click(); await p.keyboard.type(c);
  await p.getByRole("button", { name: /entrar no painel/i }).click();
  await p.getByText("Visão geral").first().waitFor({ timeout: 30000 }); await p.waitForTimeout(3000);
  // sino: o aviso do bloqueio pelo Admin
  await p.getByRole("button", { name: /Notificações/ }).first().click(); await p.waitForTimeout(1500);
  const sino = t(await p.getByRole("dialog", { name: "Notificações" }).innerText());
  console.log("### SINO ::", sino.slice(0, 900));
  await p.screenshot({ path: `${OUT}/sino-bloqueio-admin-desktop.png` });
  // pé do menu e sair
  const pe = p.locator("aside").last();
  await p.getByRole("dialog", { name: "Notificações" }).getByText("Acesso da equipe bloqueado").first().click({ timeout: 15000 });
  await p.waitForTimeout(3000);
  console.log("### URL APOS TOCAR NO AVISO", p.url());
  await p.screenshot({ path: `${OUT}/auditoria-apos-aviso-desktop.png` });
  await pe.getByRole("button", { name: /Sair da conta/ }).click();
  await p.waitForTimeout(5000);
  console.log("### URL APOS SAIR", p.url(), "| SAIDAS", JSON.stringify(respostas));
  console.log("### TELA APOS SAIR ::", t(await p.locator("body").innerText()).slice(0, 300));
  await p.screenshot({ path: `${OUT}/apos-sair-desktop.png` });
  await p.goto("/"); await p.waitForTimeout(3000);
  console.log("### VOLTAR AO PAINEL SEM LOGIN ->", p.url());
  expect(p.url()).toMatch(/entrar/);
});
