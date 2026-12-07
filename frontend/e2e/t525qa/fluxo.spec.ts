import { test, type Page } from "@playwright/test";
import { readFileSync, writeFileSync } from "node:fs";
const F = "C:/Users/Jota/AppData/Local/Temp/claude/s/574064408069/scratchpad/codigo-qa.txt";
const OUT = "C:/Users/Jota/Documents/giro-qa/tarefas/handoffs/anexos/T-525/qa";
const t = (s: string) => s.replace(/\n+/g, " | ");
async function codigo(): Promise<string> {
  console.log("PEDIR_CODIGO");
  for (let i = 0; i < 600; i++) { const s = readFileSync(F, "utf8").trim(); if (/^\d{6}$/.test(s)) { writeFileSync(F, ""); return s; } await new Promise(r => setTimeout(r, 1000)); }
  throw new Error("sem código");
}
async function corpo(page: Page) { return t(await page.locator("body").innerText()); }
async function pronto(page: Page) { await page.waitForLoadState("networkidle").catch(() => {}); await page.waitForTimeout(1000); }

test("fluxo da leva 1", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://admin.localhost:3000" });
  const page = await ctx.newPage();
  let linkDeEntrada = "";
  page.on("response", async (r) => { if (/acessos-suporte\/$/.test(r.url()) && r.request().method() === "POST" && r.status() === 201) { try { linkDeEntrada = (await r.json()).url_entrada ?? ""; console.log("CACHE-CONTROL 201:", r.headers()["cache-control"]); } catch {} } });
  const shot = async (nome: string, v: "desktop" | "celular") => page.screenshot({ path: `${OUT}/${nome}-${v}.png`, fullPage: true });
  // 1. login
  await page.goto("/plataforma/entrar");
  await page.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await page.getByLabel("Senha").fill("giro-dev-2026");
  const c = await codigo();
  await page.locator(".wl-otp input").first().click(); await page.keyboard.type(c);
  await page.getByRole("button", { name: /entrar no painel/i }).click();
  await page.waitForURL(/\/plataforma\/?$/, { timeout: 20000 });
  await pronto(page);

  // 2. empresas e filtro Estado
  await page.goto("/plataforma/empresas"); await pronto(page);
  const sel = page.getByLabel("Estado", { exact: true }); await sel.waitFor();
  for (const est of ["inadimplente", "ativa", "em teste", "suspensa", "cancelada", "todos"]) {
    await sel.selectOption({ label: `Estado: ${est}` }); await page.waitForTimeout(1500);
    const sit = t(await page.locator("section[aria-label=Empresas]").innerText());
    console.log(`ESTADO ${est} -> ${page.url()} :: ${sit.slice(0, 420)}`);
    if (est === "inadimplente") await shot("empresas-filtro-estado", "desktop");
  }
  // 3. detalhes
  const ids: Record<string, string> = {};
  await page.goto("/plataforma/empresas"); await pronto(page);
  const hrefs = await page.getByRole("link", { name: /^Abrir/ }).evaluateAll(l => l.map(a => (a as HTMLAnchorElement).getAttribute("href")));
  console.log("HREFS", JSON.stringify(hrefs));
  const ordem = ["Estrada Fácil", "Vento Sul", "Roda Vida", "Pedalada", "Moto Rápida"];
  ordem.forEach((n, i) => { ids[n] = hrefs[i]!.split("/").pop()!; });
  for (const nome of ["Moto Rápida", "Roda Vida", "Pedalada", "Estrada Fácil"]) {
    await page.goto(`/plataforma/empresas/${ids[nome]}`); await pronto(page);
    console.log(`DETALHE ${nome} ${page.url()} :: ${(await corpo(page)).slice(0, 3000)}`);
    await shot(`empresa-detalhe-${nome.split(" ")[0].toLowerCase()}`, "desktop");
  }
  console.log("IDS", JSON.stringify(ids));

  // 4. suporte com 2ª etapa
  await page.goto(`/plataforma/empresas/${ids["Moto Rápida"]}/suporte`); await pronto(page);
  await shot("suporte-formulario", "desktop");
  await page.getByLabel("Motivo").fill("QA T-525 conferência da leva 1");
  const antes = ctx.pages().length;
  const popupP = ctx.waitForEvent("page", { timeout: 90000 }).catch(() => null);
  await page.getByRole("button", { name: /entrar por/i }).click();
  await page.waitForTimeout(2500);
  console.log("APOS CLICAR:", (await corpo(page)).slice(0, 700));
  await shot("suporte-pede-2etapa", "desktop");
  if (await page.locator(".wl-otp input").count()) {
    const c2 = await codigo();
    await page.locator(".wl-otp input").first().click(); await page.keyboard.type(c2);
    const b = page.getByRole("button", { name: /confirmar|continuar|enviar/i }).last();
    if (await b.count()) await b.click(); else await page.keyboard.press("Enter");
  }
  const popup = await popupP;
  await page.waitForTimeout(3000);
  console.log("TELA DEPOIS:", (await corpo(page)).slice(0, 600));
  await shot("suporte-acesso-aberto", "desktop");
  if (popup) {
    await popup.waitForLoadState("networkidle").catch(() => {}); await popup.waitForTimeout(2500);
    const u = new URL(popup.url());
    console.log("POPUP host/path/fragmento?", u.host, u.pathname, "hash:", u.hash ? "(tinha)" : "(vazio)", "search:", u.search || "(vazio)");
    console.log("POPUP corpo:", (await corpo(popup)).slice(0, 500));
    await popup.screenshot({ path: `${OUT}/suporte-aba-da-empresa-desktop.png`, fullPage: true });
    // 2ª abertura do mesmo link, em outro contexto
    if (linkDeEntrada) {
      const u2 = new URL(linkDeEntrada); console.log("URL_ENTRADA host:", u2.host, "path:", u2.pathname, "fragmento:", u2.hash ? "sim" : "não", "query:", u2.search || "(vazia)");
      const ctx2 = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "pt-BR" });
      const p2 = await ctx2.newPage();
      await p2.goto(linkDeEntrada); await p2.waitForLoadState("networkidle").catch(() => {}); await p2.waitForTimeout(2500);
      console.log("2ª ABERTURA (outro navegador):", (await corpo(p2)).slice(0, 400));
      await p2.screenshot({ path: `${OUT}/suporte-link-ja-usado-desktop.png`, fullPage: true });
      await p2.goto(linkDeEntrada); await p2.waitForTimeout(2000);
      console.log("3ª ABERTURA:", (await corpo(p2)).slice(0, 300));
      await ctx2.close();
    } else console.log("SEM url_entrada capturada");
  } else console.log("SEM POPUP");
  console.log("PAGES", ctx.pages().map(p => p.url().replace(/#.*/, "#…")));
  // Guarda a URL de entrada pelo histórico do popup, se ainda disponível
  await ctx.storageState({ path: `.t525qa-estado/estado-sessao.json` });
  // 5. auditoria
  await page.goto("/plataforma/auditoria"); await pronto(page);
  console.log("AUDITORIA:", (await corpo(page)).slice(0, 2500));
  await shot("auditoria-depois-do-suporte", "desktop");
  for (const aba of ["Acessos de suporte", "Cobrança", "Configurações", "Segurança"]) {
    await page.getByRole("button", { name: aba, exact: true }).click(); await page.waitForTimeout(1200);
    console.log(`ABA ${aba}:`, t(await page.locator("section[aria-label=Eventos]").innerText()).slice(0, 900));
  }
  await page.goto(`/plataforma/auditoria?empresa=${ids["Moto Rápida"]}`); await pronto(page);
  console.log("AUDITORIA EMPRESA MR:", t(await page.locator("section[aria-label=Eventos]").innerText()).slice(0, 900));
  await shot("auditoria-filtro-empresa", "desktop");
  await page.goto(`/plataforma/auditoria?empresa=${ids["Roda Vida"]}`); await pronto(page);
  console.log("AUDITORIA EMPRESA RV:", t(await page.locator("section[aria-label=Eventos]").innerText()).slice(0, 900));

  // 6. celular, mesma sessão
  await page.setViewportSize({ width: 390, height: 844 });
  for (const [rota, nome] of [["/plataforma", "visao-geral"], ["/plataforma/empresas", "empresas"], [`/plataforma/empresas/${ids["Moto Rápida"]}`, "empresa-detalhe"], [`/plataforma/empresas/${ids["Moto Rápida"]}/suporte`, "suporte-formulario"], ["/plataforma/auditoria", "auditoria"]]) {
    await page.goto(rota); await pronto(page); await shot(nome, "celular");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    console.log(`CELULAR ${nome} overflow-x=${overflow}`);
  }
  await page.goto("/plataforma"); await pronto(page);
  const menu = page.getByRole("button", { name: /menu/i }).first();
  if (await menu.count()) { await menu.click(); await page.waitForTimeout(800); console.log("MENU CELULAR:", (await corpo(page)).slice(0, 500)); await shot("menu", "celular"); }
  await ctx.close();
});
