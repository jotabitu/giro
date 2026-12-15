// T-538 (QA), 2ª rodada: conferência curta, só de leitura, das correções dos PRs 899, 900, 901, 902 e 904.
// QA_ETAPA=07: relógio em 07 out (cartão, celular, atividade, datas do Meu perfil e do sino).
// QA_ETAPA=08: relógio em 08 out, depois de rodar as tarefas diárias (aviso agrupado de parcelas atrasadas).
// O código da Mariana vem de codigo-mariana-r2.txt (QA_SP); o Rodrigo não pede código.
import { test, type Page } from "@playwright/test";
import { readFileSync, writeFileSync, existsSync, statSync } from "node:fs";

const SP = process.env.QA_SP!;
const ETAPA = process.env.QA_ETAPA ?? "07";
const OUT = "C:/Users/bituj/Documents/giro-qa/tarefas/handoffs/anexos/T-538";
const t = (s: string) => s.replace(/\n+/g, " | ");
const corpo = async (p: Page) => t(await p.locator("body").innerText());
const pronto = async (p: Page) => { await p.waitForLoadState("networkidle").catch(() => {}); await p.waitForTimeout(1500); };
const sinoBtn = (p: Page) => p.getByRole("button", { name: /Notificações/ }).first();
async function codigo(arq: string, inicio: number) {
  console.log("PEDIR_CODIGO", arq, new Date().toISOString());
  for (let i = 0; i < 3000; i++) {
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
const base = { locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://motorapida.localhost:3000" };

test(`rodada 2, etapa ${ETAPA}`, async ({ browser }) => {
  test.setTimeout(60 * 60_000);
  // --- Rodrigo (sem código)
  const rctx = await browser.newContext({ ...base, viewport: { width: 1440, height: 900 } });
  const r = await rctx.newPage();
  await entrar(r, "rodrigo@motorapida.com.br");
  console.log("### RODRIGO FAIXA ::", (await corpo(r)).match(/Data simulada[^|]*/)?.[0] ?? "sem faixa de data simulada");
  console.log("### RODRIGO PE ::", t(await r.locator("aside").first().innerText()).slice(-200));
  if (ETAPA === "07") {
    await r.goto("/perfil"); await pronto(r);
    console.log("### RODRIGO PERFIL ::", (await corpo(r)).slice(0, 3500));
    await r.screenshot({ path: `${OUT}/r2-perfil-rodrigo-desktop.png`, fullPage: true });
  }
  await r.goto("/inicio"); await pronto(r);
  console.log("### RODRIGO SINO botão:", await sinoBtn(r).getAttribute("aria-label"), "|", t(await sinoBtn(r).innerText()));
  await sinoBtn(r).click(); await r.waitForTimeout(1500);
  const dlg = r.getByRole("dialog").first();
  console.log("### RODRIGO SINO ABERTO ::", t(await ((await dlg.count()) ? dlg : r.locator("body")).innerText()).slice(0, 2500));
  await r.screenshot({ path: `${OUT}/r2-sino-rodrigo-${ETAPA}out-desktop.png` });
  // --- Mariana (com código)
  const dctx = await browser.newContext({ ...base, viewport: { width: 1440, height: 900 } });
  const p = await dctx.newPage(); p.setDefaultTimeout(15000);
  await entrar(p, "mariana@motorapida.com.br", `${SP}/codigo-mariana-r2.txt`);
  console.log("### MARIANA PE ::", t(await p.locator("aside").first().innerText()).slice(-220));
  console.log("### MARIANA SINO botão:", await sinoBtn(p).getAttribute("aria-label"), "|", t(await sinoBtn(p).innerText()));
  await sinoBtn(p).click(); await p.waitForTimeout(1500);
  console.log("### MARIANA SINO ABERTO ::", t(await p.locator("body").innerText()).slice(0, 2500));
  await p.screenshot({ path: `${OUT}/r2-sino-mariana-${ETAPA}out-desktop.png` });
  await p.keyboard.press("Escape");
  if (ETAPA === "07") {
    await p.goto("/perfil"); await pronto(p);
    console.log("### MARIANA PERFIL ::", (await corpo(p)).slice(0, 4500));
    await p.screenshot({ path: `${OUT}/r2-perfil-mariana-desktop.png`, fullPage: true });
    const estado = `${SP}/t538-r2-estado.json`;
    await dctx.storageState({ path: estado });
    const cel = await browser.newContext({ ...base, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, storageState: estado });
    const m = await cel.newPage();
    await m.goto("/perfil"); await pronto(m);
    console.log("### MARIANA PERFIL CELULAR ::", (await corpo(m)).slice(0, 4500));
    await m.screenshot({ path: `${OUT}/r2-perfil-mariana-celular.png`, fullPage: true });
    await m.goto("/inicio"); await pronto(m);
    await sinoBtn(m).click(); await m.waitForTimeout(1500);
    console.log("### MARIANA SINO CELULAR ::", (await corpo(m)).slice(0, 1500));
    await m.screenshot({ path: `${OUT}/r2-sino-mariana-celular.png` });
  } else {
    const agrupado = p.getByText(/parcelas atrasadas hoje/).first();
    console.log("### MARIANA aviso agrupado:", await agrupado.count());
    if (await agrupado.count()) {
      await agrupado.click(); await p.waitForURL(/receber/, { timeout: 15000 }).catch(() => {}); await pronto(p);
      console.log("### MARIANA APÓS CLICAR URL:", p.url(), "| botão:", await sinoBtn(p).getAttribute("aria-label"));
    }
    await p.goto("/perfil"); await pronto(p);
    console.log("### MARIANA INPUTS ::", JSON.stringify(await p.locator("input").evaluateAll((i) => i.map((x) => [(x as HTMLInputElement).name, (x as HTMLInputElement).type, (x as HTMLInputElement).value]).filter((x) => x[1] !== "file"))));
    console.log("### MARIANA ATIVIDADE ::", (await corpo(p)).split("Atividade recente")[1]?.slice(0, 400));
  }
});
