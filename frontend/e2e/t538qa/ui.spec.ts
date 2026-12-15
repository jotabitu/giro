// T-538 (QA): leitura de tela e capturas do Meu perfil, do pé do menu e do sino da locadora, em 1440 e em 390.
// O código da Mariana vem de codigo-mariana-ui.txt (QA_SP); Rodrigo não pede código.
import { test, type Page } from "@playwright/test";
import { readFileSync, writeFileSync, existsSync, statSync } from "node:fs";

const SP = process.env.QA_SP!;
const OUT = "C:/Users/bituj/Documents/giro-qa/tarefas/handoffs/anexos/T-538";
const t = (s: string) => s.replace(/\n+/g, " | ");
const corpo = async (p: Page) => t(await p.locator("body").innerText());
const pronto = async (p: Page) => { await p.waitForLoadState("networkidle").catch(() => {}); await p.waitForTimeout(1500); };
async function codigo(arq: string, inicio: number) {
  console.log("PEDIR_CODIGO", arq, new Date().toISOString());
  for (let i = 0; i < 1200; i++) {
    if (existsSync(arq) && statSync(arq).mtimeMs >= inicio - 1500) { const s = readFileSync(arq, "utf8").trim().split(/\s+/).pop() ?? ""; if (/^\d{6}$/.test(s)) { writeFileSync(arq, ""); return s; } }
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error("sem código");
}
async function entrar(p: Page, email: string, arq?: string) {
  await p.goto("/entrar"); await pronto(p);
  await p.locator("input[name=email]").fill(email);
  await p.locator("input[name=senha]").fill("giro-dev-2026");
  const ini = Date.now();
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  if (arq) {
    await p.getByLabel("Dígito 1 de 6").click();
    const c = await codigo(arq, ini);
    await p.keyboard.type(c);
    await p.getByRole("button", { name: "Entrar", exact: true }).click();
  }
  await p.waitForURL(/\/inicio/, { timeout: 30000 });
  await pronto(p);
}

test("meu perfil, pé do menu e sino", async ({ browser }) => {
  test.setTimeout(25 * 60_000);
  const base = { locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://motorapida.localhost:3000" };
  // --- Rodrigo (sem código)
  const rctx = await browser.newContext({ ...base, viewport: { width: 1440, height: 900 } });
  const r = await rctx.newPage();
  await entrar(r, "rodrigo@motorapida.com.br");
  console.log("### RODRIGO PE ::", t(await r.locator("aside").first().innerText()).slice(-200));
  console.log("### RODRIGO PE aria ::", await r.locator("a[aria-label^='Meu perfil']").first().getAttribute("aria-label").catch(() => "sem link com aria-label"));
  await r.goto("/perfil"); await pronto(r);
  console.log("### RODRIGO PERFIL ::", (await corpo(r)).slice(0, 3500));
  await r.screenshot({ path: `${OUT}/perfil-rodrigo-desktop.png`, fullPage: true });
  // --- Mariana (com código)
  const dctx = await browser.newContext({ ...base, viewport: { width: 1440, height: 900 } });
  const p = await dctx.newPage();
  await entrar(p, "mariana@motorapida.com.br", `${SP}/codigo-mariana-ui.txt`);
  console.log("### MARIANA INICIO ::", (await corpo(p)).slice(0, 500));
  console.log("### MARIANA PE ::", t(await p.locator("aside").first().innerText()).slice(-220));
  await p.screenshot({ path: `${OUT}/inicio-mariana-desktop.png` });
  const link = p.locator("a[href='/perfil']").first();
  console.log("### MARIANA link perfil aria-label:", await link.getAttribute("aria-label"), "| aria-current:", await link.getAttribute("aria-current"));
  await link.click(); await pronto(p);
  console.log("### MARIANA PERFIL URL", p.url(), "| aria-current no pé:", await p.locator("a[href='/perfil']").first().getAttribute("aria-current"));
  console.log("### MARIANA PERFIL ::", (await corpo(p)).slice(0, 4500));
  await p.screenshot({ path: `${OUT}/perfil-mariana-desktop.png`, fullPage: true });
  // sino
  await p.goto("/inicio"); await pronto(p);
  await p.getByRole("button", { name: /Notificações/ }).first().click().catch(() => console.log("sem botão Notificações"));
  await p.waitForTimeout(1500);
  console.log("### SINO ::", (await corpo(p)).slice(0, 2500));
  await p.screenshot({ path: `${OUT}/sino-mariana-desktop.png` });
  await p.keyboard.press("Escape");
  // tema escuro pela tela
  await p.goto("/perfil"); await pronto(p);
  await p.getByRole("button", { name: /^Escuro/ }).or(p.getByText("Escuro", { exact: true })).first().click().catch(() => console.log("sem botão Escuro"));
  await p.waitForTimeout(800);
  console.log("### TEMA data-theme:", await p.evaluate(() => document.documentElement.getAttribute("data-theme") ?? document.documentElement.className));
  await p.screenshot({ path: `${OUT}/perfil-mariana-escuro-desktop.png` });
  await p.getByText("Claro", { exact: true }).first().click().catch(() => {});
  await p.waitForTimeout(500);
  // --- celular com a mesma sessão
  const estado = `${SP}/t538-ui-estado.json`;
  await dctx.storageState({ path: estado });
  const cel = await browser.newContext({ ...base, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, storageState: estado });
  const m = await cel.newPage();
  await m.goto("/inicio"); await pronto(m);
  console.log("### CELULAR INICIO ::", (await corpo(m)).slice(0, 400));
  await m.screenshot({ path: `${OUT}/inicio-mariana-celular.png` });
  await m.getByRole("button", { name: /Notificações/ }).first().click().catch(() => console.log("sem sino no celular"));
  await m.waitForTimeout(1500);
  console.log("### SINO CELULAR ::", (await corpo(m)).slice(0, 1500));
  await m.screenshot({ path: `${OUT}/sino-mariana-celular.png` });
  await m.keyboard.press("Escape");
  for (const rota of ["/mais", "/perfil"]) {
    await m.goto(rota); await pronto(m);
    console.log(`### CELULAR ${rota} ::`, (await corpo(m)).slice(0, 3500));
    await m.screenshot({ path: `${OUT}/${rota.slice(1)}-mariana-celular.png`, fullPage: true });
  }
});
