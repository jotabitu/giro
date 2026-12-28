// T-539 (QA): capturas e leitura de tela do Meu perfil e do sino do painel, no computador (1440) e no celular (390).
// O código de 2 etapas do Dono vem do arquivo codigo-dono-ui.txt (QA_SP).
import { test, type Page } from "@playwright/test";
import { readFileSync, writeFileSync, existsSync } from "node:fs";

const SP = process.env.QA_SP!;
const OUT = "C:/Users/bituj/Documents/giro-qa/tarefas/handoffs/anexos/T-539";
const ARQ = `${SP}/codigo-dono-ui.txt`;
const t = (s: string) => s.replace(/\n+/g, " | ");
const corpo = async (p: Page) => t(await p.locator("body").innerText());
const pronto = async (p: Page) => { await p.waitForLoadState("networkidle").catch(() => {}); await p.waitForTimeout(1500); };
async function codigo() {
  console.log("PEDIR_CODIGO dono-ui", new Date().toISOString());
  for (let i = 0; i < 900; i++) { if (existsSync(ARQ)) { const s = readFileSync(ARQ, "utf8").trim(); if (/^\d{6}$/.test(s)) { writeFileSync(ARQ, ""); return s; } } await new Promise((r) => setTimeout(r, 1000)); }
  throw new Error("sem código");
}

test("meu perfil e sino", async ({ browser }) => {
  test.setTimeout(20 * 60_000);
  const base = { locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://admin.localhost:3000" };
  const desk = await browser.newContext({ ...base, viewport: { width: 1440, height: 900 } });
  const p = await desk.newPage();
  await p.goto("/plataforma/entrar"); await pronto(p);
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  const c = await codigo();
  await p.locator(".wl-otp input").first().click(); await p.keyboard.type(c);
  await p.getByRole("button", { name: /entrar no painel/i }).click();
  await p.getByText("Visão geral").first().waitFor({ timeout: 30000 });
  await pronto(p);
  await p.screenshot({ path: `${OUT}/visao-geral-desktop.png` });
  const aside = p.locator("aside, nav").first();
  console.log("### MENU PE :: ", t(await p.locator("aside").last().innerText()).slice(-260));
  // pé do menu abre Meu perfil
  await p.getByRole("link", { name: /Dono|Jota/ }).last().click().catch(async () => { await p.getByText("Dono", { exact: true }).last().click(); });
  await pronto(p);
  console.log("### PERFIL URL", p.url());
  console.log("### PERFIL ::", (await corpo(p)).slice(0, 3000));
  await p.screenshot({ path: `${OUT}/perfil-desktop.png`, fullPage: true });
  // sino
  await p.goto("/"); await pronto(p);
  await p.getByRole("button", { name: /Notificações/ }).first().click(); await p.waitForTimeout(1500);
  console.log("### SINO ::", (await corpo(p)).slice(0, 2500));
  await p.screenshot({ path: `${OUT}/sino-desktop.png` });
  await p.getByRole("button", { name: /Não lidas/ }).first().click().catch(() => {}); await p.waitForTimeout(800);
  await p.screenshot({ path: `${OUT}/sino-nao-lidas-desktop.png` });
  await p.keyboard.press("Escape");
  // celular com a mesma sessão (cookie)
  const estado = `${SP}/t539-ui-estado.json`;
  await desk.storageState({ path: estado });
  const cel = await browser.newContext({ ...base, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, storageState: estado });
  const m = await cel.newPage();
  await m.goto("/"); await pronto(m);
  console.log("### CELULAR URL", m.url(), (await corpo(m)).slice(0, 300));
  await m.screenshot({ path: `${OUT}/visao-geral-celular.png` });
  await m.getByRole("button", { name: /Notificações/ }).first().click().catch(() => console.log("sem botão de sino no celular")); await m.waitForTimeout(1500);
  console.log("### SINO CELULAR ::", (await corpo(m)).slice(0, 1500));
  await m.screenshot({ path: `${OUT}/sino-celular.png` });
  await m.keyboard.press("Escape"); await m.goto("/perfil"); await pronto(m);
  console.log("### PERFIL CELULAR ::", (await corpo(m)).slice(0, 2500));
  await m.screenshot({ path: `${OUT}/perfil-celular.png`, fullPage: true });
});
