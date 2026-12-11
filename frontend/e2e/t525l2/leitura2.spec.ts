import { test } from "@playwright/test";
import { OUT, corpo, pronto, entrar } from "./util";
test("leitura2", async ({ browser }) => {
  const { page } = await entrar(browser);
  const shot = (n: string) => page.screenshot({ path: `${OUT}/${n}.png`, fullPage: true });
  const ver = async (nome: string, url: string, n = 2500) => { await page.goto(url); await pronto(page); console.log(`### ${nome} ${page.url()} :: ${(await corpo(page)).slice(0, n).replace(/^.*?Sair \| /, "")}`); await shot(nome); };
  // abas da cobrança
  await page.goto("/cobranca"); await pronto(page);
  for (const aba of ["Atrasadas", "Em aberto", "Pagas", "Todas"]) {
    await page.getByText(new RegExp("^" + aba + " [0-9]")).first().click(); await page.waitForTimeout(1500);
    console.log(`### ABA ${aba} linhas:`, JSON.stringify(await page.locator("tbody tr").allInnerTexts().then(a => a.map(s => s.replace(/\s+/g, " ").slice(0, 80)))));
  }
  for (const id of [1, 2, 3, 4, 5, 6, 7, 8]) await ver(`fatura-${id}`, `/cobranca/${id}`, 1800);
  await ver("cobrar-6", "/cobranca/6/cobrar", 2500);
  await ver("cobrar-1", "/cobranca/1/cobrar", 2000);
  await ver("cobrar-atrasadas", "/cobranca/cobrar-atrasadas", 2000);
  for (const [n, id] of [["moto-rapida", 2], ["pedalada", 3], ["roda-vida", 4], ["vento-sul", 5], ["estrada", 6]] as const) {
    await ver(`detalhe-${n}`, `/empresas/${id}`, 1500);
    console.log(`ACOES ${n}:`, JSON.stringify(await page.getByRole("link").allInnerTexts().then(a => a.filter(s => /plano|estender|suspender|reativar|suporte|cobrar/i.test(s)))), JSON.stringify(await page.getByRole("button").allInnerTexts()));
    await ver(`mudar-plano-${n}`, `/empresas/${id}/mudar-plano`, 2200);
    await ver(`estender-${n}`, `/empresas/${id}/estender-teste`, 1500);
    await ver(`suspender-${n}`, `/empresas/${id}/suspender`, 1500);
  }
});
