import { expect, test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

// Conferência manual do #807 no admin.localhost (rotas do painel sem /plataforma). Não entra no PR.
const BASE = "http://admin.localhost:3000";
const ARQUIVO_DO_CODIGO = "C:/Users/Jota/AppData/Local/Temp/claude/s/574064408069/scratchpad/codigo-fe.txt";

async function codigoNovo(pagina: Page, desde: number): Promise<string> {
  for (;;) {
    await pagina.waitForTimeout(1500);
    if (existsSync(ARQUIVO_DO_CODIGO) && statSync(ARQUIVO_DO_CODIGO).mtimeMs > desde) {
      const c = readFileSync(ARQUIVO_DO_CODIGO, "utf8").replace(/\D/g, "");
      if (c.length === 6) return c;
    }
  }
}

test("painel sem prefixo no admin.localhost", async ({ browser }) => {
  test.setTimeout(20 * 60_000);
  const pagina = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  const caminho = () => new URL(pagina.url()).pathname + new URL(pagina.url()).search;

  // Aquece as rotas (a 1ª visita compila no dev) antes de gastar o código de 2 etapas.
  for (const r of ["/", "/empresas", "/auditoria", "/entrar"]) {
    await pagina.goto(`${BASE}${r}`);
    await pagina.waitForURL(/\/entrar/, { timeout: 120_000 });
  }

  // Sem sessão: volta ao login com ?proximo= sem prefixo.
  await pagina.goto(`${BASE}/empresas?busca=moto`);
  await pagina.waitForURL(/\/entrar\?proximo=/, { timeout: 60_000 });
  console.log("SEM SESSAO ->", caminho());
  expect(caminho()).toBe("/entrar?proximo=%2Fempresas%3Fbusca%3Dmoto");

  // Link antigo com prefixo no host admin: 308.
  await pagina.goto(`${BASE}/plataforma/entrar?proximo=%2Fempresas`);
  await pagina.waitForURL(/\/entrar\?proximo=/);
  expect(new URL(pagina.url()).pathname).toBe("/entrar");

  await pagina.goto(`${BASE}/entrar?proximo=%2Fempresas%3Fbusca%3Dmoto`);
  await pagina.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await pagina.getByLabel("Senha").fill("giro-dev-2026");
  await pagina.getByLabel("Dígito 1 de 6").click();
  console.log("PRONTO PARA O CODIGO");
  await pagina.keyboard.type(await codigoNovo(pagina, Date.now()));
  await pagina.getByRole("button", { name: "Entrar no painel" }).click();

  // Depois do login vai para o ?proximo= sem prefixo.
  await pagina.waitForURL(/\/empresas\?busca=moto/, { timeout: 60_000, waitUntil: "commit" });
  console.log("DEPOIS DO LOGIN ->", caminho());
  await pagina.waitForSelector("text=Empresas", { timeout: 90_000 });

  // Menu: links sem prefixo e item ativo.
  await pagina.waitForSelector("aside a[aria-current=page]", { timeout: 60_000 });
  const hrefs = await pagina.locator("aside a").evaluateAll((as) => as.map((a) => a.getAttribute("href")));
  console.log("MENU", JSON.stringify(hrefs));
  expect(hrefs.length).toBeGreaterThan(2);
  expect(hrefs.every((h) => !h?.startsWith("/plataforma"))).toBe(true);
  await expect(pagina.locator("aside a[aria-current=page]")).toHaveAttribute("href", "/empresas");

  // Visão geral em "/".
  await pagina.goto(`${BASE}/`);
  await pagina.waitForSelector("text=Precisam de você", { timeout: 90_000 });
  await expect(pagina.locator("aside a[aria-current=page]")).toHaveAttribute("href", "/");

  // Detalhe da empresa: menu ativo em /empresas/{id}, links sem prefixo.
  await pagina.goto(`${BASE}/empresas`);
  await pagina.getByRole("link", { name: /^Abrir / }).first().click();
  await pagina.waitForURL(/\/empresas\/\d+$/, { timeout: 60_000 });
  console.log("DETALHE ->", caminho());
  await expect(pagina.locator("aside a[aria-current=page]")).toHaveAttribute("href", "/empresas");
  const links = await pagina.locator("main a").evaluateAll((as) => as.map((a) => a.getAttribute("href")));
  console.log("LINKS DO DETALHE", JSON.stringify(links));
  expect(links.every((h) => !h?.startsWith("/plataforma"))).toBe(true);

  // Auditoria com filtro de empresa.
  await pagina.goto(`${BASE}/auditoria`);
  await pagina.waitForSelector("text=Auditoria de acessos", { timeout: 90_000 });
  await expect(pagina.locator("aside a[aria-current=page]")).toHaveAttribute("href", "/auditoria");

  // Caminhos fora do painel: 404. Link antigo com prefixo: 308.
  const r404 = await pagina.goto(`${BASE}/locacoes`);
  console.log("/locacoes ->", r404?.status());
  expect(r404?.status()).toBe(404);
  await pagina.goto(`${BASE}/plataforma/empresas?busca=x`);
  await pagina.waitForURL(/\/empresas\?busca=x$/);
  expect(new URL(pagina.url()).pathname).toBe("/empresas");
  const evil = await pagina.request.get(`${BASE}/plataforma//evil.com`, { maxRedirects: 0 });
  console.log("/plataforma//evil.com ->", evil.status(), evil.headers()["location"] ?? "");
  // O Next colapsa o "//" antes do middleware: o destino fica relativo e no mesmo host.
  const loc = evil.headers()["location"] ?? "";
  expect(evil.status() === 404 || (evil.status() === 308 && /^\/[^/\\]/.test(loc))).toBe(true);

  // Convite antigo: o fragmento sobrevive ao 308.
  await pagina.goto(`${BASE}/plataforma/convite#abc123`);
  await pagina.waitForURL(/\/convite/);
  console.log("CONVITE ANTIGO ->", pagina.url());

  // Sair volta para /entrar.
  await pagina.goto(`${BASE}/`);
  await pagina.getByRole("button", { name: "Sair" }).first().click();
  await pagina.waitForURL(/\/entrar/, { timeout: 30_000 });
  console.log("DEPOIS DE SAIR ->", caminho());
  expect(new URL(pagina.url()).pathname).toBe("/entrar");
});
