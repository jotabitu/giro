import { test, type Page } from "@playwright/test";
import { entrar, api, corpo, log, PASTA } from "./apoio";

// Continuação do `gravando` (CA-418-15 e 17): recoloca o PVF-2B18 à venda, confere, restaura o seed e lê a auditoria.
const L = (s: string) => log("_gravando.log", s);
const cartao = (page: Page, placa: string) => page.locator("article").filter({ hasText: placa }).first();
test("restaura PVF e confere auditoria", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "grava dados");
  await entrar(page, "mariana");
  const m0 = await api(page, "GET", "/vendas/mostruario/");
  if (!m0.json.veiculos.some((x: any) => x.placa === "PVF-2B18")) {
    await page.goto("/veiculos/113"); await page.waitForLoadState("networkidle").catch(() => {}); await page.waitForTimeout(1500);
    await page.getByRole("button", { name: "Colocar à venda" }).first().click(); await page.waitForTimeout(800);
    await page.getByLabel("Valor de venda").fill("1550000"); 
    await page.getByRole("button", { name: "Colocar à venda" }).last().click(); await page.waitForTimeout(2500);
  }
  await page.goto("/vendas/vitrine"); await page.waitForLoadState("networkidle").catch(() => {}); await page.waitForTimeout(1500);
  const c = await cartao(page, "PVF-2B18").innerText();
  L(`CA-15 PVF de volta: ${c.replace(/\n+/g, " / ")}; total cartões ${await page.locator("article").count()}; ordem: ${(await api(page, "GET", "/vendas/mostruario/")).json.veiculos.map((x: any) => x.placa).slice(0, 4).join(",")}`);
  await page.screenshot({ path: `${PASTA}/pvf-recolocado-1440.png` });
  // restaura o seed: No site e destaque no PVF
  await cartao(page, "PVF-2B18").getByRole("switch").or(cartao(page, "PVF-2B18").getByLabel(/no site/i)).first().click(); await page.waitForTimeout(1500);
  await cartao(page, "PVF-2B18").getByRole("button", { name: "Destacar" }).click(); await page.waitForTimeout(1500);
  const f = (await corpo(page)).match(/\d+ de \d+ veículos[^\n]*/)?.[0];
  L(`restaurado: ${f}; PVF=${(await cartao(page, "PVF-2B18").innerText()).replace(/\n+/g, " / ").slice(-60)}`);
  const ev = await api(page, "GET", "/auditoria/eventos/?por_pagina=60");
  const lista: any[] = ev.json?.resultados ?? [];
  L(`auditoria (mais recentes):`);
  for (const e of lista.filter((x) => /vitrine|veiculo|no_site|destaque|venda/i.test(x.acao + x.resumo)).slice(0, 22)) L(`  ${e.ocorrido_em} | ${e.ator?.nome} | ${e.acao} | ${e.resumo} | ${e.detalhe} | ${e.regra}`);
});
