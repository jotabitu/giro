import { test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

// Conferência manual dos planos em gaveta (CA-525-28 a 35). Não entra no PR. Só por clique.
const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3000";
const PASTA = "C:/Users/bituj/AppData/Local/Temp/claude/63208c74eacc9b51/ba168ee1-b4bf-495e-98d8-918dfc8f64d9/scratchpad";
const CODIGO = `${PASTA}/codigo.txt`;
const ESTADO = `${PASTA}/estado-dono.json`;

const foto = (p: Page, nome: string, cheia = false) => p.screenshot({ path: `${SAIDA}/${nome}.png`, fullPage: cheia, style: "nextjs-portal { display: none !important }" });

async function passo(nome: string, f: () => Promise<void>, p: Page) {
  try {
    await f();
    console.log("OK", nome);
  } catch (e) {
    console.log("FALHOU", nome, String(e).split("\n")[0]);
    await foto(p, `gaveta-ERRO-${nome}`).catch(() => {});
  }
}

async function entrar(p: Page) {
  const desde = Date.now();
  console.log("ESPERANDO O CODIGO", new Date().toTimeString().slice(0, 8));
  let codigo = "";
  while (!codigo) {
    await p.waitForTimeout(1000);
    if (existsSync(CODIGO) && statSync(CODIGO).mtimeMs > desde) {
      const lido = readFileSync(CODIGO, "utf8").replace(/\D/g, "");
      if (lido.length === 6) codigo = lido;
    }
  }
  await p.goto(`${BASE}/entrar`);
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  await p.getByLabel("Dígito 1 de 6").click();
  await p.keyboard.type(codigo);
  await p.getByRole("button", { name: "Entrar no painel" }).click();
}

/** Fotografa a gaveta aberta em 1440 e em 390 e fecha por Cancelar. */
async function gaveta(p: Page, nome: string, espera: string) {
  await p.waitForSelector(`text=${espera}`);
  await p.waitForTimeout(1200);
  await foto(p, `${nome}-1440`);
  await p.setViewportSize({ width: 390, height: 844 });
  await p.waitForTimeout(1200);
  await foto(p, `${nome}-390`);
  await p.setViewportSize({ width: 1440, height: 1000 });
  await p.waitForTimeout(500);
  await p.getByRole("link", { name: "Cancelar" }).click();
  await p.waitForURL(`${BASE}/planos`);
  await p.waitForTimeout(800);
}

test("planos em gaveta", async ({ browser }) => {
  test.setTimeout(30 * 60_000);
  // Abre uma página antes de pedir o código: o servidor de desenvolvimento compila agora, não com o código correndo.
  const salva = existsSync(ESTADO);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, ...(salva ? { storageState: ESTADO } : {}) });
  const p = await ctx.newPage();
  if (salva) await p.goto(`${BASE}/`);
  else {
    await p.goto(`${BASE}/entrar`, { timeout: 120_000 });
    await entrar(p);
  }
  await p.waitForSelector("text=Precisam de você", { timeout: 120_000 });
  await ctx.storageState({ path: ESTADO });
  console.log("LOGIN OK");

  await passo("lista", async () => {
    await p.getByRole("link", { name: "Planos e preços" }).first().click();
    await p.waitForSelector("text=Novo plano", { timeout: 120_000 });
    await p.waitForTimeout(1500);
    await foto(p, "planos-lista-1440", true);
    await p.setViewportSize({ width: 390, height: 844 });
    await p.waitForTimeout(1200);
    await foto(p, "planos-lista-390", true);
    await p.setViewportSize({ width: 1440, height: 1000 });
    await p.waitForTimeout(500);
  }, p);
  await passo("editar", async () => {
    await p.getByRole("link", { name: "Editar Profissional", exact: true }).click();
    await gaveta(p, "planos-editar", "Meses cobrados no anual");
  }, p);
  await passo("novo", async () => {
    await p.getByRole("link", { name: /Novo plano/ }).first().click();
    await gaveta(p, "planos-novo", "Começar de");
  }, p);
  await passo("duplicar", async () => {
    await p.getByRole("link", { name: "Duplicar Completo", exact: true }).click();
    await gaveta(p, "planos-duplicar", "Começar de");
  }, p);
  await ctx.storageState({ path: ESTADO });
});
