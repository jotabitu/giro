import { expect, test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

// Conferência manual do Meu perfil e do sino do painel (T-539). Não entra no PR. Só por clique.
const SAIDA = "../tarefas/handoffs/anexos/T-539";
const BASE = "http://admin.localhost:3000";
const PASTA = "C:/Users/bituj/AppData/Local/Temp/claude/63208c74eacc9b51/ba168ee1-b4bf-495e-98d8-918dfc8f64d9/scratchpad";
const CODIGO = `${PASTA}/codigo.txt`;
const QUEM = (process.env.QUEM ?? "dono") as "dono" | "diego";
const EMAIL = QUEM === "dono" ? "dono@giro.example" : "diego@giro.example";
const ESTADO = `${PASTA}/estado-painel-${QUEM}.json`;

const foto = (p: Page, nome: string, cheia = true) => p.screenshot({ path: `${SAIDA}/${QUEM}-${nome}.png`, fullPage: cheia, style: "nextjs-portal { display: none !important }" });

async function entrar(p: Page) {
  const desde = Date.now();
  await p.goto(`${BASE}/entrar`, { timeout: 120_000 });
  console.log("ESPERANDO O CODIGO", new Date().toTimeString().slice(0, 8));
  let codigo = "";
  while (!codigo) {
    await p.waitForTimeout(1000);
    if (existsSync(CODIGO) && statSync(CODIGO).mtimeMs > desde) {
      const lido = readFileSync(CODIGO, "utf8").replace(/\D/g, "");
      if (lido.length === 6) codigo = lido;
    }
  }
  await p.getByLabel("E-mail da equipe").fill(EMAIL);
  await p.getByLabel("Senha").fill("giro-dev-2026");
  await p.getByLabel("Dígito 1 de 6").click();
  await p.keyboard.type(codigo);
  await p.getByRole("button", { name: "Entrar no painel" }).click();
}

const noTopo = (p: Page) => p.evaluate(() => { window.scrollTo(0, 0); document.querySelectorAll("aside").forEach((a) => (a.scrollTop = 0)); });

async function tema(p: Page, rotulo: "Claro" | "Escuro") {
  await p.getByRole("group", { name: "Tema" }).getByRole("button", { name: rotulo }).click();
  await expect(p.locator("html")).toHaveAttribute("data-theme", rotulo === "Claro" ? "light" : "dark");
  await p.waitForTimeout(1200);
}

test(`painel: meu perfil e sino (${QUEM})`, async ({ browser }) => {
  test.setTimeout(30 * 60_000);
  const salva = existsSync(ESTADO);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, ...(salva ? { storageState: ESTADO } : {}) });
  const p = await ctx.newPage();
  const erros: string[] = [];
  p.on("console", (m) => m.type() === "error" && erros.push(m.text().slice(0, 200)));
  if (salva) await p.goto(`${BASE}/`);
  else await entrar(p);
  await p.waitForSelector("text=Precisam de você", { timeout: 120_000 });
  await ctx.storageState({ path: ESTADO });
  console.log("LOGIN OK");

  await p.getByRole("link", { name: /^Meu perfil/ }).first().click();
  await p.waitForSelector("text=Dados pessoais", { timeout: 120_000 });
  await p.waitForTimeout(2500);
  console.log((await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 1800));

  for (const [rotulo, nome] of [["Claro", "claro"], ["Escuro", "escuro"]] as const) {
    await p.setViewportSize({ width: 1440, height: 1000 });
    await tema(p, rotulo);
    await noTopo(p);
    await foto(p, `perfil-${nome}-1440`);
    const sino = p.getByRole("button", { name: /^Notificações/ }).first();
    await sino.click();
    await expect(p.getByRole("dialog", { name: "Notificações" })).toBeVisible();
    await p.waitForTimeout(1000);
    await foto(p, `sino-${nome}-1440`, false);
    await p.keyboard.press("Escape");
    await p.setViewportSize({ width: 390, height: 844 });
    await p.waitForTimeout(1200);
    await noTopo(p);
    await foto(p, `perfil-${nome}-390`);
    await p.getByRole("button", { name: /^Notificações/ }).first().click();
    await p.waitForTimeout(1200);
    await foto(p, `sino-${nome}-390`, false);
    await p.keyboard.press("Escape");
    await p.getByRole("button", { name: "Abrir menu" }).click();
    await p.waitForTimeout(800);
    await foto(p, `menu-celular-${nome}-390`, false);
    await p.keyboard.press("Escape");
  }
  await p.setViewportSize({ width: 1440, height: 1000 });
  await tema(p, "Claro");
  await ctx.storageState({ path: ESTADO });
  console.log("ERROS NO CONSOLE", JSON.stringify(erros));
});
