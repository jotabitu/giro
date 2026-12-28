import { test } from "@playwright/test";
import { OUT, corpo, pronto, login } from "./util";
test("leitura", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "pt-BR", timezoneId: "America/Sao_Paulo", baseURL: "http://admin.localhost:3000" });
  const page = await ctx.newPage();
  await login(page);
  const shot = (n: string) => page.screenshot({ path: `${OUT}/${n}.png`, fullPage: true });
  const ver = async (nome: string, url: string) => { await page.goto(url); await pronto(page); console.log(`### ${nome} ${page.url()} :: ${(await corpo(page)).slice(0, 3500)}`); await shot(nome); };
  await ver("cobranca", "/cobranca");
  const hrefs = await page.locator("a[href*='/cobranca/']").evaluateAll(l => l.map(a => (a as HTMLAnchorElement).getAttribute("href")));
  console.log("HREFS-COBRANCA", JSON.stringify(hrefs));
  console.log("BOTOES-COBRANCA", JSON.stringify(await page.getByRole("button").allInnerTexts()), JSON.stringify(await page.getByRole("link").allInnerTexts()));
  for (const aba of ["Atrasadas", "Em aberto", "Pagas"]) { await page.getByRole("tab", { name: new RegExp(aba) }).click().catch(async () => { await page.getByText(new RegExp(`^${aba}`)).first().click(); }); await page.waitForTimeout(1200); console.log(`### ABA ${aba} :: ${(await corpo(page)).slice(0, 1500)}`); }
  await ver("cancelamentos", "/cancelamentos");
  await ver("empresas", "/empresas");
  const emp = await page.getByRole("link", { name: /^Abrir/ }).evaluateAll(l => l.map(a => (a as HTMLAnchorElement).getAttribute("href")));
  console.log("HREFS-EMPRESAS", JSON.stringify(emp));
  await ver("empresas-nova", "/empresas/nova");
  await ver("visao-geral", "/");
});
