import { test, type Page } from "@playwright/test";
import { entrar, api, corpo, log, PASTA } from "./apoio";

// Completo, GRAVA dados (CA-418-12 a 17) e restaura o estado do seed no fim. Só no desktop, para não gravar duas vezes.
const L = (s: string) => log("_gravando.log", s);
const cartao = (page: Page, placa: string) => page.locator("article").filter({ hasText: placa }).first();
const faixa = async (page: Page) => ((await corpo(page)).match(/Vitrine (publicada|fora do ar)[^\n]*|\d+ de \d+ veículos[^\n]*/g) ?? []).join(" | ");
async function abrir(page: Page) {
  await page.goto("/vendas/vitrine");
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(1500);
}
async function eventos(page: Page, n = 6) {
  const r = await api(page, "GET", "/auditoria/eventos/?por_pagina=40");
  const lista: any[] = r.json?.resultados ?? r.json?.results ?? r.json?.eventos ?? [];
  return lista.slice(0, n).map((e) => `${e.acao ?? e.descricao ?? ""} [${e.autor?.nome ?? e.autor_nome ?? e.autor ?? "?"}] ${JSON.stringify(e.depois ?? e.detalhes ?? "").slice(0, 120)}`);
}

test.describe.configure({ mode: "serial" });
test("gravando: faixa, No site, destaque, configuração, saída de à venda", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "grava dados: só no desktop");
  await entrar(page, "mariana");
  const probe = await api(page, "GET", "/auditoria/eventos/");
  L(`auditoria: ${probe.status} chaves=${Object.keys(probe.json ?? {}).join(",")} primeiro=${JSON.stringify((probe.json?.resultados ?? probe.json?.results ?? probe.json?.eventos ?? [])[0]).slice(0, 500)}`);
  await abrir(page);
  L(`CA-12 inicial: ${await faixa(page)}`);

  // CA-12: desligar e ligar a chave do site
  const chave = page.getByRole("switch", { name: "Site publicado" }).or(page.getByLabel("Site publicado")).first();
  await chave.click(); await page.waitForTimeout(1500);
  L(`CA-12 depois de desligar: ${await faixa(page)}; PVE no site? ${await cartao(page, "PVE-1A07").getByText("Fora do site").count() === 0}; PVF em destaque? ${await cartao(page, "PVF-2B18").getByText(/Em destaque/).count() > 0}`);
  await page.screenshot({ path: `${PASTA}/faixa-fora-do-ar-1440.png` });
  const rb = await api(page, "GET", "/vendas/mostruario/");
  L(`CA-09 vitrine fora do ar: PVF enviar_link=${JSON.stringify(rb.json?.veiculos?.find((x: any) => x.placa === "PVF-2B18")?.acoes?.enviar_link)}`);
  await chave.click(); await page.waitForTimeout(1500);
  L(`CA-12 depois de ligar: ${await faixa(page)}`);

  // CA-13: No site do PVE (desliga, liga); PVG sem foto recusado
  const noSitePVE = cartao(page, "PVE-1A07").getByRole("switch").or(cartao(page, "PVE-1A07").getByLabel(/no site/i)).first();
  await noSitePVE.click(); await page.waitForTimeout(1500);
  L(`CA-13 PVE fora: ${await faixa(page)}; cartão: ${await cartao(page, "PVE-1A07").getByText("Fora do site").count() > 0}`);
  await page.screenshot({ path: `${PASTA}/no-site-pve-desligado-1440.png` });
  const rec = await api(page, "POST", "/vendas/vitrine/veiculos/114/no-site/", { no_site: true });
  L(`CA-13 PVG no-site -> ${rec.status} ${rec.json?.mensagem}`);
  await noSitePVE.click(); await page.waitForTimeout(1500);
  L(`CA-13 PVE de volta: ${await faixa(page)}`);

  // CA-14: destacar o PVE; o PVF volta a "Destacar"
  await cartao(page, "PVE-1A07").getByRole("button", { name: "Destacar" }).click(); await page.waitForTimeout(1500);
  L(`CA-14 PVE destacado: PVE=${(await cartao(page, "PVE-1A07").innerText()).replace(/\n+/g, " / ").slice(0, 160)}; PVF=${(await cartao(page, "PVF-2B18").innerText()).replace(/\n+/g, " / ").slice(0, 160)}`);
  await page.screenshot({ path: `${PASTA}/destaque-pve-1440.png` });
  const d = await api(page, "POST", "/vendas/vitrine/veiculos/114/destacar/", {});
  L(`CA-14 PVG destacar -> ${d.status} ${d.json?.mensagem}`);
  await cartao(page, "PVF-2B18").getByRole("button", { name: "Destacar" }).click(); await page.waitForTimeout(1500);
  L(`CA-14 PVF destacado de volta: PVF=${(await cartao(page, "PVF-2B18").innerText()).replace(/\n+/g, " / ").slice(0, 120)}`);

  // CA-16: configuração, validações e salvar (restaura o título)
  const tituloOriginal = "Moto revisada, com histórico de cada quilômetro";
  await page.getByRole("button", { name: "Configurar vitrine" }).click(); await page.waitForTimeout(800);
  const titulo = page.getByLabel("Título", { exact: true });
  await titulo.fill("Título QA T-418");
  await page.getByRole("button", { name: "Salvar alterações" }).click(); await page.waitForTimeout(1500);
  L(`CA-16 salvou: botão=${await page.locator("section[aria-label='Configurar vitrine'] button").first().innerText()}`);
  for (const [campo, corpoRuim] of [["titulo 81", { titulo: "x".repeat(81) }], ["etiqueta 41", { etiqueta: "x".repeat(41) }], ["apoio 201", { texto_apoio: "x".repeat(201) }], ["whatsapp curto", { whatsapp: "859999900" }]] as const) {
    const r = await api(page, "PATCH", "/vendas/vitrine/", corpoRuim);
    L(`CA-16 ${campo} -> ${r.status} ${JSON.stringify(r.json?.detalhes ?? r.json?.mensagem).slice(0, 200)}`);
  }
  await titulo.fill(tituloOriginal);
  await page.getByRole("button", { name: /Salvar alterações|Alterações salvas/ }).click(); await page.waitForTimeout(1500);
  await page.screenshot({ path: `${PASTA}/configurar-salvo-1440.png`, fullPage: true });

  // CA-15: PVF sai de à venda e volta
  L(`CA-15 antes: ${await faixa(page)}`);
  await page.goto("/veiculos/113"); await page.waitForLoadState("networkidle").catch(() => {}); await page.waitForTimeout(1500);
  await page.getByRole("button", { name: "Voltar para a frota" }).first().click(); await page.waitForTimeout(800);
  const conf = page.getByRole("button", { name: /Voltar para a frota|Confirmar/ }).last(); await conf.click(); await page.waitForTimeout(2000);
  await abrir(page);
  L(`CA-15 PVF fora: cartões=${await page.locator("article").count()}; PVF presente? ${await cartao(page, "PVF-2B18").count()}; ${await faixa(page)}; destaque algum: ${(await corpo(page)).match(/Em destaque/g)?.length ?? 0}`);
  await page.screenshot({ path: `${PASTA}/pvf-voltou-para-frota-1440.png` });
  await page.goto("/veiculos/113"); await page.waitForLoadState("networkidle").catch(() => {}); await page.waitForTimeout(1500);
  await page.getByRole("button", { name: "Colocar à venda" }).first().click(); await page.waitForTimeout(1000);
  L(`CA-15 colocar à venda: ${(await corpo(page)).split("\n").filter((l) => /venda|Confirmar|R\$/.test(l)).slice(0, 8).join(" | ")}`);
  await page.screenshot({ path: `${PASTA}/colocar-a-venda-1440.png` });
});
