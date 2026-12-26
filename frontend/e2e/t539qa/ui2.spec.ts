// T-539 (QA): pé do menu -> Meu perfil, campos, foto/aparência, e "Sair da conta" (1440). Código do dono: codigo-dono-ui.txt.
import { test } from "@playwright/test";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
const SP = process.env.QA_SP!;
const OUT = "C:/Users/bituj/Documents/giro-qa/tarefas/handoffs/anexos/T-539";
const ARQ = `${SP}/codigo-dono-ui.txt`;
const t = (s: string) => s.replace(/\n+/g, " | ");
async function codigo() {
  console.log("PEDIR_CODIGO dono-ui2", new Date().toISOString());
  for (let i = 0; i < 900; i++) { if (existsSync(ARQ)) { const s = readFileSync(ARQ, "utf8").trim(); if (/^\d{6}$/.test(s)) { writeFileSync(ARQ, ""); return s; } } await new Promise((r) => setTimeout(r, 1000)); }
  throw new Error("sem código");
}
test("pe do menu e meu perfil", async ({ browser }) => {
  test.setTimeout(15 * 60_000);
  const ctx = await browser.newContext({ locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://admin.localhost:3000", viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  await p.goto("/plataforma/entrar"); await p.waitForLoadState("networkidle").catch(() => {});
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  const c = await codigo();
  await p.locator(".wl-otp input").first().click(); await p.keyboard.type(c);
  await p.getByRole("button", { name: /entrar no painel/i }).click();
  await p.getByText("Visão geral").first().waitFor({ timeout: 30000 });
  await p.waitForTimeout(2000);
  // links e botões do pé do menu
  const pe = p.locator("aside").last();
  console.log("### PE LINKS", JSON.stringify(await pe.getByRole("link").evaluateAll((l) => l.map((a) => `${(a as HTMLElement).innerText.replace(/\n/g, " ")} -> ${a.getAttribute("href")} ${a.getAttribute("aria-current") ?? ""}`))));
  console.log("### PE BOTOES", JSON.stringify(await pe.getByRole("button").evaluateAll((l) => l.map((a) => `${a.getAttribute("aria-label") ?? ""}|${(a as HTMLElement).innerText}`))));
  await p.getByRole("link", { name: /Jota/ }).first().click();
  await p.waitForLoadState("networkidle").catch(() => {}); await p.waitForTimeout(2000);
  console.log("### URL APOS CLICAR NO NOME", p.url());
  console.log("### PE NO PERFIL", JSON.stringify(await pe.getByRole("link").evaluateAll((l) => l.map((a) => `${(a as HTMLElement).innerText.replace(/\n/g, " ")} aria-current=${a.getAttribute("aria-current")}`))));
  console.log("### PERFIL ::", t(await p.locator("main").innerText()).slice(0, 2500));
  const campos = await p.locator("label, [class*=field__label]").allInnerTexts();
  console.log("### ROTULOS", JSON.stringify(campos));
  console.log("### TEM", JSON.stringify({ apelido: /Como prefere ser chamad|Primeiro nome ou apelido/.test(await p.locator("body").innerText()), filiais: /\bFiliais\b/.test(await p.locator("main").innerText()), quemMuda: /Quem muda é o Dono/.test(await p.locator("main").innerText()) }));
  await p.screenshot({ path: `${OUT}/perfil-desktop.png`, fullPage: true });
  await p.getByRole("button", { name: /Sair da conta/ }).first().click();
  await p.waitForTimeout(3000);
  console.log("### URL APOS SAIR", p.url());
  await p.screenshot({ path: `${OUT}/apos-sair-desktop.png` });
});
