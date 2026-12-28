// T-539 (QA): repete o clique no pé do menu com a sessão salva, esperando mais e registrando erros do navegador.
import { test } from "@playwright/test";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
const SP = process.env.QA_SP!;
const OUT = "C:/Users/bituj/Documents/giro-qa/tarefas/handoffs/anexos/T-539";
test("pe do menu sem novo codigo", async ({ browser }) => {
  test.setTimeout(5 * 60_000);
  const ctx = await browser.newContext({ locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://admin.localhost:3000", viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  p.on("console", (m) => { if (["error", "warning"].includes(m.type())) console.log("CONSOLE", m.type(), m.text().slice(0, 200)); });
  p.on("pageerror", (e) => console.log("PAGEERROR", String(e).slice(0, 200)));
  p.on("response", (r) => { if (r.status() >= 400) console.log("HTTP", r.status(), r.request().method(), r.url().slice(0, 120)); });
  const ARQ = `${SP}/codigo-dono-ui.txt`;
  console.log("PEDIR_CODIGO dono-ui3", new Date().toISOString());
  let c = ""; for (let i = 0; i < 900 && !c; i++) { if (existsSync(ARQ)) { const v = readFileSync(ARQ, "utf8").trim(); if (/^[0-9]{6}$/.test(v)) { c = v; writeFileSync(ARQ, ""); } } await p.waitForTimeout(1000); }
  await p.goto("/plataforma/entrar");
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example"); await p.getByLabel("Senha").fill("giro-dev-2026");
  await p.locator(".wl-otp input").first().click(); await p.keyboard.type(c);
  await p.getByRole("button", { name: /entrar no painel/i }).click();
  await p.getByText("Visão geral").first().waitFor({ timeout: 30000 }); await p.waitForTimeout(4000);
  console.log("### ENTROU?", p.url(), (await p.locator("body").innerText()).slice(0, 80).replace(/\n/g, " | "));
  const pe = p.locator("aside").last();
  await pe.getByRole("link", { name: /Jota/ }).click();
  await p.waitForTimeout(8000);
  console.log("### URL APOS CLICAR NO NOME", p.url());
  console.log("### H1", await p.locator("h1").allInnerTexts());
  console.log("### MAIN ::", (await p.locator("main").innerText()).replace(/\n+/g, " | ").slice(0, 2600));
  console.log("### TEM", JSON.stringify({ apelido: /Como prefere ser chamad|Primeiro nome ou apelido/.test(await p.locator("body").innerText()), filiais: /\bFiliais\b/.test(await p.locator("main").innerText()), quemMuda: /Quem muda é o Dono/.test(await p.locator("main").innerText()) }));
  console.log("### PE ATUAL", JSON.stringify(await pe.getByRole("link").evaluateAll((l) => l.filter((a) => a.getAttribute("aria-current")).map((a) => `${(a as HTMLElement).innerText.replace(/\n/g, " ")}=${a.getAttribute("aria-current")}`))));
  await p.screenshot({ path: `${OUT}/perfil-desktop.png`, fullPage: true });
  await pe.getByRole("button", { name: /Sair da conta/ }).click();
  await p.waitForTimeout(8000);
  console.log("### URL APOS SAIR", p.url());
  await p.screenshot({ path: `${OUT}/apos-sair-desktop.png` });
});
