import { test } from "@playwright/test";
import { readFileSync } from "node:fs";
test("css", async ({ page }) => {
  const css = readFileSync("src/design-system/componentes.css", "utf8");
  await page.setContent(`<style>:root{--space-10:40px;--space-22:88px;--brand:#cf0}@layer components{${"/*x*/"}} ${css.replace(/^@import.*$/m, "")}</style><span class="wl-avatar wl-avatar--lg">MC</span><div class="wl-profile"><span class="wl-profile__av">MC</span></div>`);
  console.log(await page.evaluate(() => [".wl-avatar", ".wl-profile__av"].map((s) => { const c = getComputedStyle(document.querySelector(s)!); return `${s} bg=${c.backgroundColor} w=${c.width} br=${c.borderRadius}`; }).join(" | ")));
});
