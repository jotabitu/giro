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
const corpo = async (p: Page) => t(await p.locator("body").innerText());

async function acao(page: Page, empresa: string, nome: string) {
  await page.goto("/admin/plataforma/empresa/");
  await page.locator("tr", { hasText: empresa }).locator("input[type=checkbox]").check();
  await page.locator("select[name=action]").selectOption({ label: nome });
  await page.getByRole("button", { name: /^(Ir|Go)$/ }).click();
  await page.waitForLoadState("networkidle");
}

test("admin: ciclo agendado e link de uso único", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "pt-BR", baseURL: "http://localhost:8000" });
  const page = await ctx.newPage();
  await page.goto("/admin/login/");
  await page.fill("#id_username", "dono@giro.example");
  await page.fill("#id_password", "giro-dev-2026");
  await page.fill("#id_otp_token", await codigo());
  await page.click("input[type=submit]");
  await page.waitForLoadState("networkidle");
  console.log("ADMIN URL", page.url());
  await ctx.storageState({ path: ".t525qa-estado/estado-admin.json" });

  // PLT-04: agendar anual na Pedalada e desfazer
  await acao(page, "Pedalada", "Mudar plano ou ciclo");
  console.log("FORM MUDAR:", (await corpo(page)).slice(0, 700));
  await page.screenshot({ path: `${OUT}/admin-mudar-ciclo-form.png`, fullPage: true });
  await page.locator("select[name=ciclo]").selectOption("anual");
  await page.fill("[name=motivo]", "QA T-525: agendar anual");
  await page.locator("form[method=post] [type=submit]").last().click();
  await page.waitForLoadState("networkidle");
  console.log("APOS AGENDAR:", (await corpo(page)).slice(0, 500));
  await page.screenshot({ path: `${OUT}/admin-ciclo-agendado.png`, fullPage: true });

  await acao(page, "Pedalada", "Mudar plano ou ciclo");
  console.log("FORM COM AGENDADO:", (await corpo(page)).slice(0, 700));
  await page.screenshot({ path: `${OUT}/admin-ciclo-agendado-aviso.png`, fullPage: true });
  await page.locator("select[name=ciclo]").selectOption("mensal");
  await page.fill("[name=motivo]", "QA T-525: desfazer o agendado");
  await page.locator("form[method=post] [type=submit]").last().click();
  await page.waitForLoadState("networkidle");
  console.log("APOS DESFAZER:", (await corpo(page)).slice(0, 500));
  await page.screenshot({ path: `${OUT}/admin-ciclo-desfeito.png`, fullPage: true });
  // desfazer de novo: sem agendado
  await acao(page, "Pedalada", "Mudar plano ou ciclo");
  await page.locator("select[name=ciclo]").selectOption("mensal");
  await page.fill("[name=motivo]", "QA T-525: de novo");
  await page.locator("form[method=post] [type=submit]").last().click();
  await page.waitForLoadState("networkidle");
  console.log("DESFAZER SEM AGENDADO:", (await corpo(page)).slice(0, 500));

  // link de uso único pelo Admin
  await acao(page, "Moto Rápida", "Entrar como suporte");
  await page.fill("[name=motivo]", "QA T-525 admin link");
  await page.locator("form[method=post] [type=submit]").last().click();
  await page.waitForLoadState("networkidle");
  const txt = await corpo(page);
  console.log("ADMIN SUPORTE RESP:", txt.slice(0, 700));
  const href = await page.locator("a:has-text('Abrir')").first().getAttribute("href");
  console.log("ADMIN LINK tem fragmento:", !!href && href.includes("#"), "query:", href ? new URL(href).search || "(vazia)" : "?");
  await page.screenshot({ path: `${OUT}/admin-suporte-link.png`, fullPage: true });
  const resp = await page.reload().catch(() => null);
  console.log("RELOAD DA RESPOSTA:", (await corpo(page)).slice(0, 300));
  if (href) {
    const c2 = await browser.newContext({ locale: "pt-BR" });
    const p2 = await c2.newPage();
    await p2.goto(href); await p2.waitForLoadState("networkidle").catch(() => {}); await p2.waitForTimeout(2500);
    console.log("1ª ABERTURA ADMIN:", (await corpo(p2)).slice(0, 250));
    const c3 = await browser.newContext({ locale: "pt-BR" });
    const p3 = await c3.newPage();
    await p3.goto(href); await p3.waitForLoadState("networkidle").catch(() => {}); await p3.waitForTimeout(2500);
    console.log("2ª ABERTURA ADMIN:", (await corpo(p3)).slice(0, 250));
    await p3.screenshot({ path: `${OUT}/admin-suporte-link-ja-usado.png` });
  }
  await ctx.close();
});
