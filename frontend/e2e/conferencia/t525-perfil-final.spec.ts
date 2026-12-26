import { expect, test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

// Conferência manual do Meu perfil e do sino (T-538). Não entra no PR. Só por clique.
const SAIDA = "../tarefas/handoffs/anexos/T-538";
const BASE = "http://motorapida.localhost:3000";
const PASTA = "C:/Users/bituj/AppData/Local/Temp/claude/63208c74eacc9b51/ba168ee1-b4bf-495e-98d8-918dfc8f64d9/scratchpad";
const CODIGO = `${PASTA}/codigo.txt`;
const ESTADO = `${PASTA}/estado-mariana.json`;

const foto = (p: Page, nome: string, cheia = true) => p.screenshot({ path: `${SAIDA}/${nome}.png`, fullPage: cheia, style: "nextjs-portal { display: none !important }" });

async function entrar(p: Page) {
  await p.goto(`${BASE}/entrar`, { timeout: 120_000 });
  await p.locator("input[name=email]").fill("mariana@motorapida.com.br");
  await p.locator("input[name=senha]").fill("giro-dev-2026");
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
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  await p.getByLabel("Dígito 1 de 6").click({ timeout: 60_000 });
  await p.keyboard.type(codigo);
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
}

/** Página e menu lateral no topo, para a linha da marca (com o sino) aparecer. */
const noTopo = (p: Page) => p.evaluate(() => { window.scrollTo(0, 0); document.querySelectorAll("aside").forEach((a) => (a.scrollTop = 0)); });

/** Escolhe o tema pelo botão e só fotografa depois que a página trocou. */
async function tema(p: Page, rotulo: "Claro" | "Escuro") {
  await p.getByRole("group", { name: "Tema" }).getByRole("button", { name: rotulo }).click();
  await expect(p.locator("html")).toHaveAttribute("data-theme", rotulo === "Claro" ? "light" : "dark");
  await p.waitForTimeout(1200);
}

async function sino(p: Page, nome: string) {
  await p.getByRole("button", { name: /^Notificações/ }).first().click();
  await p.waitForSelector("text=Marcar todas como lidas");
  await p.waitForTimeout(1200);
  await foto(p, nome, false);
  await p.keyboard.press("Escape");
  await p.waitForTimeout(600);
}

test("meu perfil e sino", async ({ browser }) => {
  test.setTimeout(30 * 60_000);
  const salva = existsSync(ESTADO);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, ...(salva ? { storageState: ESTADO } : {}) });
  const p = await ctx.newPage();
  const erros: string[] = [];
  p.on("console", (m) => m.type() === "error" && erros.push(m.text().slice(0, 200)));
  if (salva) await p.goto(`${BASE}/inicio`);
  else await entrar(p);
  await p.waitForSelector("nav", { timeout: 120_000 });
  await ctx.storageState({ path: ESTADO });
  console.log("LOGIN OK");
  await p.getByRole("link", { name: /Mariana/ }).first().click();
  await p.waitForSelector("text=Dados pessoais", { timeout: 120_000 });
  await p.waitForTimeout(2500);

  for (const [rotulo, nome] of [["Claro", "claro"], ["Escuro", "escuro"]] as const) {
    await p.setViewportSize({ width: 1440, height: 1000 });
    await tema(p, rotulo);
    await noTopo(p);
    await foto(p, `perfil-${nome}-1440`);
    await sino(p, `sino-${nome}-1440`);
    await p.setViewportSize({ width: 390, height: 844 });
    await p.waitForTimeout(1200);
    await noTopo(p);
    await foto(p, `perfil-${nome}-390`);
    await sino(p, `sino-${nome}-390`);
  }
  await p.setViewportSize({ width: 1440, height: 1000 });
  await tema(p, "Claro");
  await noTopo(p);
  const sinoDoMenu = p.getByRole("button", { name: /^Notificações/ }).first();
  const popup = p.getByRole("dialog", { name: "Notificações" });
  await sinoDoMenu.click();
  await expect(popup).toBeFocused();
  console.log("POPUP", JSON.stringify(await popup.boundingBox()), "SINO", JSON.stringify(await sinoDoMenu.boundingBox()));
  await p.keyboard.press("Escape");
  await expect(popup).toBeHidden();
  await expect(sinoDoMenu).toBeFocused();
  console.log("OK esc fecha e devolve o foco");
  await sinoDoMenu.click();
  await sinoDoMenu.click();
  await expect(popup).toBeHidden();
  console.log("OK clicar no sino de novo fecha");
  await sinoDoMenu.click();
  await p.mouse.click(1300, 900);
  await expect(popup).toBeHidden();
  console.log("OK clicar fora fecha");
  await sinoDoMenu.click();
  await expect(popup).toBeFocused();
  const controles = await popup.locator("button:not([disabled]), a[href]").count();
  for (let i = 0; i < controles; i++) await p.keyboard.press("Tab");
  await expect(popup).toBeVisible();
  await p.keyboard.press("Tab");
  await expect(popup).toBeHidden();
  await expect(sinoDoMenu).toBeFocused();
  console.log("OK Tab no ultimo fecha e devolve o foco", controles);
  await sinoDoMenu.click();
  await expect(popup).toBeFocused();
  await p.keyboard.press("Shift+Tab");
  await expect(popup).toBeHidden();
  await expect(sinoDoMenu).toBeFocused();
  console.log("OK Shift+Tab na caixa fecha e devolve o foco");
  await sinoDoMenu.click();
  await p.keyboard.press("Tab");
  await p.keyboard.press("Shift+Tab");
  await expect(popup).toBeHidden();
  console.log("OK Shift+Tab no primeiro fecha");
  await p.setViewportSize({ width: 1440, height: 560 });
  await sinoDoMenu.click();
  await p.waitForTimeout(800);
  console.log("TELA BAIXA", JSON.stringify(await popup.boundingBox()));
  await foto(p, "sino-claro-tela-baixa", false);
  await popup.getByRole("button", { name: /Aprovação pedida/ }).first().click();
  await expect(popup).toBeHidden();
  console.log("OK abrir um aviso fecha", p.url());
  await p.setViewportSize({ width: 1440, height: 1000 });
  await ctx.storageState({ path: ESTADO });
  console.log("ERROS NO CONSOLE", JSON.stringify(erros));
});
