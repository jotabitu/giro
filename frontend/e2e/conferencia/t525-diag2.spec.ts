import { test } from "@playwright/test";
test("diag2", async ({ browser }) => {
  const ctx = await browser.newContext({ storageState: "C:/Users/Jota/AppData/Local/Temp/claude/s/958774483870/scratchpad/estado-mariana.json", viewport: { width: 1440, height: 1000 } });
  const p = await ctx.newPage();
  await p.goto("http://motorapida.localhost:3000/inicio");
  await p.waitForSelector("nav", { timeout: 20_000 });
  await p.waitForTimeout(1500);
  console.log(await p.evaluate(() => {
    const sel: string[] = [];
    for (const s of Array.from(document.styleSheets)) { try { for (const r of Array.from(s.cssRules)) sel.push((r as CSSStyleRule).selectorText ?? r.constructor.name); } catch {} }
    const i = sel.findIndex((x) => x === ".wl-acoes-sep");
    const j = sel.findIndex((x) => x === ".wl-badge");
    return "total=" + sel.length + " sep=" + i + " badge=" + j + " | " + sel.slice(Math.max(0, i - 2), i + 6).join(" ; ") + " | wl-profile=" + sel.filter((x) => x.startsWith(".wl-profile")).length;
  }));
  await ctx.storageState({ path: "C:/Users/Jota/AppData/Local/Temp/claude/s/958774483870/scratchpad/estado-mariana.json" });
});
