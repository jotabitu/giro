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
const foto = (p: Page, nome: string) => p.screenshot({ path: `${SAIDA}/${nome}.png` });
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

test("recaptura da cobrança (2ª passada do design-system)", async ({ browser }) => {
  test.setTimeout(15 * 60_000);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1100 } });
  const p = await ctx.newPage();
  console.log("PRONTO PARA O CODIGO (login)", ARQUIVO_DO_CODIGO);
  const codigo = await codigoNovo(p, Date.now());
  // A página só abre depois do código: assim o CSS é o da stack já atualizada.
  await p.goto(`${BASE}/entrar`);
  await p.waitForURL(/\/entrar/, { timeout: 120_000 });
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  await p.getByLabel("Dígito 1 de 6").click();
  await p.keyboard.type(codigo);
  await p.getByRole("button", { name: "Entrar no painel" }).click();
  await p.waitForSelector("text=Precisam de você", { timeout: 120_000 });
  const fechar = async () => {
    await p.locator("dialog[open]").getByRole("link", { name: /Fechar|Cancelar/ }).first().click();
    await p.waitForURL(`${BASE}/cobranca`);
  };
  const lista = async (q = "", seletor = "tbody tr") => {
    await ir(p, `/cobranca${q}`);
    await p.waitForSelector(seletor, { timeout: 90_000 });
    await p.waitForTimeout(800);
  };

  await passo("desktop", async () => {
    await lista();
    await foto(p, "l2e-cobranca-desktop");
    await p.locator("tbody a", { hasText: /^Cobrar$/ }).first().click();
    await p.waitForSelector("dialog[open]", { timeout: 90_000 });
    await p.waitForTimeout(1500);
    console.log("GAVETA", JSON.stringify(await p.evaluate(() => { const d = document.querySelector("dialog[open]") as HTMLElement; const c = getComputedStyle(d); return { cls: d.className, w: c.width, h: c.height, m: c.margin, r: c.borderRadius, left: d.getBoundingClientRect().left }; })));
    await foto(p, "l2e-cobrar-desktop");
    await fechar();
    await p.getByRole("link", { name: "Cobrar todas atrasadas" }).click();
    await p.waitForSelector("dialog[open]", { timeout: 90_000 });
    await p.waitForTimeout(1500);
    await foto(p, "l2e-lote-desktop");
    await fechar();
  }, p);
  await passo("fatura-paga", async () => {
    await lista("?mes=2026-09");
    await foto(p, "l2e-cobranca-setembro-desktop");
    await p.locator("tr", { hasText: "Pedalada" }).getByRole("link", { name: /Recibo|Ver/ }).click();
    await p.waitForSelector("dialog[open]", { timeout: 90_000 });
    await p.waitForTimeout(1500);
    console.log("FATURA PAGA:", (await p.locator("dialog[open]").innerText()).replace(/\s+/g, " "));
    await foto(p, "l2e-fatura-paga-desktop");
    await p.locator("dialog[open]").getByRole("link", { name: "Fechar" }).click();
  }, p);
  await passo("cancelamentos-desktop", async () => {
    await ir(p, "/cancelamentos");
    await p.waitForSelector("text=Por que cancelam", { timeout: 90_000 });
    await p.waitForTimeout(800);
    await foto(p, "l2e-cancelamentos-desktop");
  }, p);

  // Celular: só a janela (a nav fixa fica no pé, sem fullPage), numa janela alta para caber a página.
  await p.setViewportSize({ width: 390, height: 1500 });
  await passo("celular", async () => {
    await lista("", "ul[aria-label=Faturas] li");
    await foto(p, "l2e-cobranca-celular");
    await p.locator("ul[aria-label=Faturas] a", { hasText: /^Cobrar$/ }).first().click();
    await p.waitForSelector("dialog[open]", { timeout: 90_000 });
    await p.waitForTimeout(1500);
    await foto(p, "l2e-cobrar-celular");
    await fechar();
    await p.getByRole("link", { name: "Cobrar todas atrasadas" }).click();
    await p.waitForSelector("dialog[open]", { timeout: 90_000 });
    await p.waitForTimeout(1500);
    await foto(p, "l2e-lote-celular");
    await fechar();
    await ir(p, "/cancelamentos");
    await p.waitForSelector("text=Por que cancelam", { timeout: 90_000 });
    await p.waitForTimeout(800);
    await foto(p, "l2e-cancelamentos-celular");
  }, p);
});
