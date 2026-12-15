// T-525 planos (QA): leitura de tela e capturas de Planos e preços, Novo plano e Editar plano, em 1440 e 390. Código do Dono em codigo-dono-ui.txt.
import { test, type Page } from "@playwright/test";
import { readFileSync, writeFileSync, existsSync, statSync } from "node:fs";

const SP = process.env.QA_SP!;
const OUT = "C:/Users/bituj/Documents/giro-qa/tarefas/handoffs/anexos/T-538";
const t = (s: string) => s.replace(/\n+/g, " | ");
const corpo = async (p: Page) => t(await p.locator("main").first().innerText().catch(async () => p.locator("body").innerText()));
const pronto = async (p: Page) => { await p.waitForLoadState("networkidle").catch(() => {}); await p.waitForTimeout(1500); };
async function codigo(arq: string, inicio: number) {
  console.log("PEDIR_CODIGO", arq, new Date().toISOString());
  for (let i = 0; i < 1200; i++) {
    if (existsSync(arq) && statSync(arq).mtimeMs >= inicio - 1500) { const s = readFileSync(arq, "utf8").trim().split(/\s+/).pop() ?? ""; if (/^\d{6}$/.test(s)) { writeFileSync(arq, ""); return s; } }
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error("sem código");
}

test("planos e preços", async ({ browser }) => {
  test.setTimeout(20 * 60_000);
  const base = { locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://admin.localhost:3000" };
  const dctx = await browser.newContext({ ...base, viewport: { width: 1440, height: 900 } });
  const p = await dctx.newPage();
  await p.goto("/plataforma/entrar"); await pronto(p);
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  const ini = Date.now();
  const c = await codigo(`${SP}/codigo-dono-ui.txt`, ini);
  await p.locator(".wl-otp input").first().click(); await p.keyboard.type(c);
  await p.getByRole("button", { name: /entrar no painel/i }).click();
  await p.getByText("Visão geral").first().waitFor({ timeout: 30000 });
  await pronto(p);
  console.log("### MENU ::", t(await p.locator("aside").first().innerText()).slice(0, 500));
  await p.goto("/plataforma/planos"); await pronto(p);
  console.log("### PLANOS ::", await corpo(p));
  await p.screenshot({ path: `${OUT}/planos-dono-desktop.png`, fullPage: true });
  await p.goto("/plataforma/planos/novo?de=2"); await pronto(p);
  console.log("### NOVO (cópia do Profissional) ::", await corpo(p));
  console.log("### NOVO valores ::", JSON.stringify(await p.locator("input, textarea, select").evaluateAll((els) => els.map((e: any) => [e.name || e.id || e.getAttribute("aria-label"), e.type, e.type === "checkbox" ? e.checked : e.value]))));
  await p.screenshot({ path: `${OUT}/plano-novo-copia-desktop.png`, fullPage: true });
  await p.goto("/plataforma/planos/1/editar"); await pronto(p);
  console.log("### EDITAR ESSENCIAL ::", await corpo(p));
  await p.screenshot({ path: `${OUT}/plano-editar-essencial-desktop.png`, fullPage: true });
  await p.goto("/plataforma/planos/2/editar"); await pronto(p);
  console.log("### EDITAR PROFISSIONAL ::", await corpo(p));
  await p.screenshot({ path: `${OUT}/plano-editar-profissional-desktop.png`, fullPage: true });
  // compra pública
  const pub = await browser.newContext({ locale: "pt-BR", viewport: { width: 1440, height: 900 }, baseURL: "http://localhost:3000" });
  const q = await pub.newPage(); await q.goto("/compra"); await pronto(q);
  console.log("### COMPRA ::", t(await q.locator("body").innerText()).slice(0, 1800));
  await q.screenshot({ path: `${OUT}/compra-planos-desktop.png`, fullPage: true });
  // celular
  const estado = `${SP}/t538-ui-plat.json`;
  await dctx.storageState({ path: estado });
  const cel = await browser.newContext({ ...base, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, storageState: estado });
  const m = await cel.newPage();
  await m.goto("/plataforma/planos"); await pronto(m);
  console.log("### PLANOS CELULAR ::", await corpo(m));
  await m.screenshot({ path: `${OUT}/planos-dono-celular.png`, fullPage: true });
  await m.goto("/plataforma/planos/2/editar"); await pronto(m);
  await m.screenshot({ path: `${OUT}/plano-editar-profissional-celular.png`, fullPage: true });
});
