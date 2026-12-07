import { test, expect } from "@playwright/test";
import { readFileSync, writeFileSync } from "node:fs";
const F = "C:/Users/Jota/AppData/Local/Temp/claude/s/574064408069/scratchpad/codigo-qa.txt";
const OUT = "C:/Users/Jota/Documents/giro-qa/tarefas/handoffs/anexos/T-525/qa";
async function codigo(): Promise<string> {
  for (let i = 0; i < 240; i++) { const s = readFileSync(F, "utf8").trim(); if (/^\d{6}$/.test(s)) { writeFileSync(F, ""); return s; } await new Promise(r => setTimeout(r, 1000)); }
  throw new Error("sem código");
}
test("login com 2 etapas", async ({ page }, info) => {
  const n = info.project.name;
  await page.goto("/plataforma/entrar");
  await page.screenshot({ path: `${OUT}/login-${n}.png` });
  console.log("TEXTO LOGIN:", (await page.locator("body").innerText()).replace(/\n+/g, " | ").slice(0, 600));
  await page.getByLabel(/e-?mail/i).fill("dono@giro.example");
  await page.getByLabel(/senha/i).first().fill("giro-dev-2026");
  const c = await codigo();
  await page.locator(".wl-otp input").first().click();
  await page.keyboard.type(c);
  await page.getByRole("button", { name: /entrar/i }).click();
  await page.waitForURL(/\/plataforma(\/)?$/, { timeout: 20000 });
  await page.context().storageState({ path: `.t525qa-estado/estado-${n}.json` });
  await page.screenshot({ path: `${OUT}/visao-geral-${n}.png`, fullPage: true });
});
