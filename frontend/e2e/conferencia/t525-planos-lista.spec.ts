import { test } from "@playwright/test";
const SAIDA = "../tarefas/handoffs/anexos/T-525";
test("planos lista com a sessão salva", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, storageState: "../../playwright-estado-planos.json" });
  const p = await ctx.newPage();
  await p.goto("http://admin.localhost:3000/");
  await p.waitForTimeout(4000);
  console.log("URL", p.url());
  await p.getByRole("link", { name: "Planos e preços" }).first().click();
  await p.waitForSelector("text=Começar de", { timeout: 5000 }).catch(() => {});
  await p.waitForTimeout(2500);
  console.log((await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 2500));
  await p.screenshot({ path: `${SAIDA}/planos-lista-1440.png`, fullPage: true });
  await p.setViewportSize({ width: 390, height: 844 });
  await p.waitForTimeout(800);
  await p.screenshot({ path: `${SAIDA}/planos-lista-390.png`, fullPage: true });
});
