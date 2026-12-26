import { test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

// Conferência manual do #823 (Cobrança e Cancelamentos, CA-525-22 a 27). Não entra no PR.
const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3000";
const ARQUIVO_DO_CODIGO = "C:/Users/Jota/AppData/Local/Temp/claude/f6b9e92c16d7df0e/e8e458a1-4eb9-4600-8c56-0184172b9655/scratchpad/codigo-l2c.txt";
const REFS = "file:///C:/Users/Jota/Documents/giro-frontend/docs/telas/html";

async function codigoNovo(pagina: Page, desde: number): Promise<string> {
  for (;;) {
    await pagina.waitForTimeout(1500);
    if (existsSync(ARQUIVO_DO_CODIGO) && statSync(ARQUIVO_DO_CODIGO).mtimeMs > desde) {
      const c = readFileSync(ARQUIVO_DO_CODIGO, "utf8").replace(/\D/g, "");
      if (c.length === 6) return c;
    }
  }
}
async function ir(p: Page, caminho: string) {
  const ok = await p.evaluate((c) => {
    const r = (window as unknown as { next?: { router?: { push: (u: string) => void } } }).next?.router;
    if (!r) return false;
    r.push(c);
    return true;
  }, caminho);
  if (!ok) throw new Error("window.next.router indisponível");
  await p.waitForURL(`${BASE}${caminho}`, { timeout: 30_000 });
}
const foto = (p: Page, nome: string) => p.screenshot({ path: `${SAIDA}/${nome}.png`, fullPage: !/fatura|cobrar|lote/.test(nome) || /celular/.test(nome) === false && false });
const texto = async (p: Page) => (await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 1400);
async function passo(nome: string, f: () => Promise<void>, p: Page) {
  try {
    await f();
    console.log("OK", nome);
  } catch (e) {
    console.log("FALHOU", nome, String(e).split("\n")[0]);
    await foto(p, `l2c-ERRO-${nome}`).catch(() => {});
  }
}

test("referências da cobrança", async ({ browser }) => {
  for (const [nome, arq, w, h] of [
    ["cobranca-desktop", "Plat-Cobranca-Desktop", 1440, 1100],
    ["cobranca-celular", "Plat-Cobranca-Mobile", 390, 1100],
    ["fatura-desktop", "Plat-Fatura-Desktop", 1440, 1000],
    ["cobrar-desktop", "Plat-Cobrar-Desktop", 1440, 1000],
    ["cobrar-celular", "Plat-Cobrar-Mobile", 390, 844],
    ["lote-desktop", "Plat-Cobrar-Lote-Desktop", 1440, 1000],
    ["cancelamentos-desktop", "Plat-Cancelamentos-Desktop", 1440, 1100],
    ["cancelamentos-celular", "Plat-Cancelamentos-Mobile", 390, 1100],
  ] as const) {
    const p = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage();
    await p.goto(`${REFS}/${arq}.dc.html`);
    await p.waitForTimeout(1500);
    await p.screenshot({ path: `${SAIDA}/l2c-ref-${nome}.png` });
    await p.close();
  }
});

test("cobrança e cancelamentos com a API real", async ({ browser }) => {
  test.setTimeout(30 * 60_000);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  p.on("response", (r) => r.url().includes("/api/plataforma/") && r.request().method() !== "GET" && console.log("RESP", r.request().method(), r.status(), r.url().split("/api/")[1]));

  await p.goto(`${BASE}/entrar`);
  await p.waitForURL(/\/entrar/, { timeout: 120_000 });
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  await p.getByLabel("Dígito 1 de 6").click();
  console.log("PRONTO PARA O CODIGO (login)", ARQUIVO_DO_CODIGO);
  await p.keyboard.type(await codigoNovo(p, Date.now()));
  await p.getByRole("button", { name: "Entrar no painel" }).click();
  await p.waitForSelector("text=Precisam de você", { timeout: 120_000 });

  await passo("cobranca", async () => {
    await ir(p, "/cobranca");
    await p.waitForSelector("text=Régua de cobrança");
    await p.waitForTimeout(800);
    console.log("COBRANCA:", await texto(p));
    console.log("MENU:", (await p.locator("nav").first().innerText()).replace(/\s+/g, " "));
    console.log("HTML-sem:", ["Exportar", "Editar régua"].map((t) => t + "=" + (0)).join(","));
    await foto(p, "l2c-cobranca-desktop");
  }, p);
  await passo("cobranca-abas", async () => {
    for (const aba of ["Atrasadas", "Em aberto", "Pagas"]) {
      await p.getByRole("button", { name: new RegExp("^" + aba) }).click();
      await p.waitForTimeout(1200);
      console.log("ABA", aba, (await p.locator("tbody").innerText().catch(() => "(vazio) " + "")).replace(/\s+/g, " ").slice(0, 300), "|", await p.locator("section[aria-label=Faturas]").innerText().then((t) => t.replace(/\s+/g, " ").slice(-120)));
    }
    await p.getByRole("button", { name: /^Todas/ }).click().catch(() => {});
  }, p);
  await passo("fatura-paga-ou-aberta", async () => {
    await ir(p, "/cobranca");
    await p.waitForSelector("tbody tr");
    const ver = p.locator("tbody a", { hasText: /^Ver$/ }).first();
    await ver.click();
    await p.waitForSelector("dialog[open]");
    await p.waitForTimeout(1000);
    console.log("FATURA:", (await p.locator("dialog[open]").innerText()).replace(/\s+/g, " "));
    await foto(p, "l2c-fatura-desktop");
    await p.locator("dialog[open]").getByRole("link", { name: "Fechar" }).click();
    await p.waitForURL(`${BASE}/cobranca`);
  }, p);
  await passo("cobrar-uma", async () => {
    await p.waitForSelector("tbody tr");
    await p.locator("tbody a", { hasText: /^Cobrar$/ }).first().click();
    await p.waitForSelector("dialog[open]");
    await p.waitForTimeout(1500);
    console.log("COBRAR:", (await p.locator("dialog[open]").innerText()).replace(/\s+/g, " "));
    await foto(p, "l2c-cobrar-desktop");
    await p.locator("dialog[open]").getByRole("button", { name: "Enviar cobrança" }).dblclick();
    await p.waitForSelector("text=Cobrança enviada.");
    await p.waitForTimeout(1500);
    console.log("COBRAR DEPOIS:", (await p.locator("dialog[open]").innerText()).replace(/\s+/g, " "));
    await foto(p, "l2c-cobrar-enviado-desktop");
    await p.locator("dialog[open]").getByRole("link", { name: "Fechar" }).click();
    await p.waitForURL(`${BASE}/cobranca`);
  }, p);
  await passo("lote", async () => {
    await p.getByRole("link", { name: "Cobrar todas atrasadas" }).click();
    await p.waitForSelector("dialog[open]");
    await p.waitForTimeout(1500);
    console.log("LOTE:", (await p.locator("dialog[open]").innerText()).replace(/\s+/g, " "));
    await foto(p, "l2c-lote-desktop");
    await p.waitForTimeout(Number(process.env.ESPERA_LOTE ?? 65_000));
    await p.locator("dialog[open]").getByRole("button", { name: /^Enviar \d+ cobran/ }).click();
    const dialogo = p.getByRole("dialog", { name: "Código de verificação" });
    try {
      await dialogo.waitFor({ timeout: 8000 });
      console.log("PRONTO PARA O CODIGO (reconfirmar)", ARQUIVO_DO_CODIGO);
      await p.getByLabel("Dígito 1 de 6").click();
      await p.keyboard.type(await codigoNovo(p, Date.now()));
      await dialogo.getByRole("button", { name: "Confirmar" }).click();
    } catch {
      console.log("sem pedido de código");
    }
    await p.waitForSelector("text=/cobran(ça|ças) enviada/", { timeout: 30_000 });
    console.log("LOTE DEPOIS:", (await p.locator("dialog[open]").innerText()).replace(/\s+/g, " "));
    await foto(p, "l2c-lote-enviado-desktop");
    await p.locator("dialog[open]").getByRole("link", { name: "Fechar" }).click();
    await p.waitForURL(`${BASE}/cobranca`);
  }, p);
  await passo("cancelamentos", async () => {
    await ir(p, "/cancelamentos");
    await p.waitForSelector("text=Por que cancelam");
    await p.waitForTimeout(800);
    console.log("CANCELAMENTOS:", await texto(p));
    console.log("MENU:", (await p.locator("nav").first().innerText()).replace(/\s+/g, " "));
    await foto(p, "l2c-cancelamentos-desktop");
  }, p);

  // Celular, na mesma sessão.
  await p.setViewportSize({ width: 390, height: 844 });
  await passo("celular", async () => {
    await ir(p, "/cobranca");
    await p.waitForSelector("text=Régua de cobrança");
    await p.waitForTimeout(800);
    await foto(p, "l2c-cobranca-celular");
    await p.locator("a", { hasText: /^Cobrar$/ }).first().click();
    await p.waitForSelector("dialog[open]");
    await p.waitForTimeout(1500);
    await foto(p, "l2c-cobrar-celular");
    await p.locator("dialog[open]").getByRole("link", { name: "Cancelar" }).or(p.locator("dialog[open]").getByRole("link", { name: "Fechar" })).first().click();
    await ir(p, "/cancelamentos");
    await p.waitForSelector("text=Por que cancelam");
    await p.waitForTimeout(800);
    await foto(p, "l2c-cancelamentos-celular");
  }, p);
});
