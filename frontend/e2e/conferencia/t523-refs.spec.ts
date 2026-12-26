// Temporário (T-523): capturas das telas de referência. Não entra no commit.
import path from "node:path";
import { pathToFileURL } from "node:url";
import { test } from "@playwright/test";

test("referencias", async ({ browser }) => {
  test.setTimeout(180_000);
  for (const tela of ["Vendas", "Venda", "Config", "Admin-RegrasNegocio"])
    for (const [sufixo, nome, w, h] of [["Desktop", "desktop", 1440, 900], ["Mobile", "celular", 390, 844]] as const) {
      const ctx = await browser.newContext({ viewport: { width: w, height: h } });
      const p = await ctx.newPage();
      await p.goto(pathToFileURL(path.resolve(process.cwd(), `../docs/telas/html/${tela}-${sufixo}.dc.html`)).href);
      await p.waitForTimeout(1500);
      await p.screenshot({ path: path.resolve(process.cwd(), `../tarefas/handoffs/anexos/T-523/frontend/ref-${tela.toLowerCase()}-${nome}.png`), fullPage: true });
      await ctx.close();
    }
});
