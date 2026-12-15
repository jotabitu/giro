// T-538 (QA): sino em 08 out, com o Rodrigo (sem código), 1440 e 390.
import { test, type Page } from "@playwright/test";

const OUT = "C:/Users/bituj/Documents/giro-qa/tarefas/handoffs/anexos/T-538";
const t = (s: string) => s.replace(/\n+/g, " | ");
const pronto = async (p: Page) => { await p.waitForLoadState("networkidle").catch(() => {}); await p.waitForTimeout(1500); };
const sinoBtn = (p: Page) => p.getByRole("button", { name: /Notificações/ }).first();

test("sino do Rodrigo em 08 out", async ({ browser }) => {
  test.setTimeout(5 * 60_000);
  const base = { locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://motorapida.localhost:3000" };
  const ctx = await browser.newContext({ ...base, viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  await p.goto("/entrar"); await pronto(p);
  await p.locator("input[name=email]").fill("rodrigo@motorapida.com.br");
  await p.locator("input[name=senha]").fill("giro-dev-2026");
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  await p.waitForURL(/\/inicio/, { timeout: 30000 }); await pronto(p);
  console.log("### SINO botão (aria):", await sinoBtn(p).getAttribute("aria-label"), "| texto:", t(await sinoBtn(p).innerText()));
  await sinoBtn(p).click(); await p.waitForTimeout(1200);
  const dlg = p.getByRole("dialog").first();
  console.log("### SINO ABERTO ::", t(await (await dlg.count() ? dlg : p.locator("body")).innerText()).slice(0, 1800));
  await p.screenshot({ path: `${OUT}/sino-rodrigo-08out-desktop.png` });
  // tocar no 1º aviso de parcela: abre a conta e marca como lido
  const antes = await p.evaluate(async () => (await fetch("/api/notificacoes/", { credentials: "include" })).status).catch(() => 0);
  await p.getByText(/venceu em 07\/10/).first().click(); await pronto(p);
  console.log("### APÓS CLICAR NO AVISO URL:", p.url());
  console.log("### botão depois:", t(await sinoBtn(p).innerText()), "| aria:", await sinoBtn(p).getAttribute("aria-label"));
  await sinoBtn(p).click(); await p.waitForTimeout(1000);
  await p.getByRole("button", { name: /Marcar todas como lidas/ }).first().click(); await p.waitForTimeout(1200);
  console.log("### após Marcar todas: botão:", t(await sinoBtn(p).innerText()), "| aria:", await sinoBtn(p).getAttribute("aria-label"));
  await p.screenshot({ path: `${OUT}/sino-rodrigo-todas-lidas-desktop.png` });
});
