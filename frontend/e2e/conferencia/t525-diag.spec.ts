import { test } from "@playwright/test";
import { readFileSync } from "node:fs";
test("diag", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const p = await ctx.newPage();
  await p.goto("http://motorapida.localhost:3000/entrar");
  await p.locator("input[name=email]").fill("mariana@motorapida.com.br");
  await p.locator("input[name=senha]").fill("giro-dev-2026");
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  await p.getByLabel("Dígito 1 de 6").waitFor({ timeout: 60_000 });
  await p.getByLabel("Dígito 1 de 6").click();
  await p.keyboard.type(readFileSync("C:/Users/Jota/AppData/Local/Temp/claude/f6b9e92c16d7df0e/e8e458a1-4eb9-4600-8c56-0184172b9655/scratchpad/codigo-l2c.txt", "utf8").replace(/\D/g, ""));
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  await p.waitForSelector("nav", { timeout: 60_000 }); await p.waitForTimeout(2000);
  await p.getByRole("link", { name: /Mariana/ }).first().click();
  await p.waitForSelector("text=Dados pessoais");
  await p.waitForTimeout(2500);
  console.log(await p.evaluate(() => {
    const achados: string[] = [];
    const visita = (regras: CSSRuleList, caminho: string) => {
      for (const r of Array.from(regras)) {
        const g = r as CSSGroupingRule & CSSStyleRule;
        if (g.selectorText === ".wl-avatar") achados.push(`${caminho} :: ${r.cssText.slice(0, 160)}`);
        if (g.cssRules && !g.selectorText) visita(g.cssRules, caminho + ">" + r.constructor.name + ":" + r.cssText.slice(0, 40).replace(/ +/g, " "));
      }
    };
    for (const s of Array.from(document.styleSheets)) { try { visita(s.cssRules, s.href ?? "inline"); } catch {} }
    const el = document.querySelector(".wl-avatar") as HTMLElement;
    return "regras=" + achados.join(" || ") + " | matches=" + el.matches(".wl-avatar") + " style=" + el.getAttribute("style") + " parent=" + el.parentElement?.className;
  }));
  await ctx.storageState({ path: "C:/Users/Jota/AppData/Local/Temp/claude/s/958774483870/scratchpad/estado-mariana.json" });
});
