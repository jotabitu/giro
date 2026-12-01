import { test } from "@playwright/test";
import { entrar, api, corpo, log, PASTA } from "./apoio";

// Sonda do Profissional (seed): menu, tela e API por perfil. Só leitura.
for (const quem of ["mariana", "rodrigo", "bruna", "joao", "lucia"]) {
  test(`sonda ${quem}`, async ({ page }, info) => {
    const larg = info.project.name === "desktop" ? "1440" : "390";
    const L = (s: string) => log(`_sonda.log`, `[${larg}][${quem}] ${s}`);
    await entrar(page, quem);
    if (larg === "390") { await page.getByRole("button", { name: /menu/i }).first().click().catch(() => {}); await page.waitForTimeout(500); }
    const links = await page.locator("a").evaluateAll((a) => a.filter((x) => /^(Vendas|Vitrine)$/.test((x as HTMLElement).innerText.trim())).map((x) => `${(x as HTMLElement).innerText.trim()}→${x.getAttribute("href")}`));
    L(`links de vendas no menu: ${links.join(" | ")}`);
    await page.screenshot({ path: `${PASTA}/menu-${quem}-${larg}.png` });
    await page.goto("/vendas/vitrine");
    await page.waitForLoadState("networkidle").catch(() => {});
    await page.waitForTimeout(1500);
    L(`/vendas/vitrine -> ${page.url()}`);
    L(`texto:\n${(await corpo(page)).slice(0, 2500)}`);
    await page.screenshot({ path: `${PASTA}/vitrine-profissional-${quem}-${larg}.png`, fullPage: true });
    const m = await api(page, "GET", "/vendas/mostruario/");
    L(`API mostruario ${m.status}; cartões=${m.json?.veiculos?.length ?? m.json?.cartoes?.length ?? "?"}; chaves=${Object.keys(m.json ?? {}).join(",")}`);
    if (larg === "1440") log(`_mostruario-${quem}.json`, JSON.stringify(m.json, null, 1));
    for (const [met, cam] of [["GET", "/vendas/vitrine/"], ["POST", "/vendas/mostruario/selecao/"]] as const) {
      const r = await api(page, met as any, cam, met === "POST" ? { veiculos: [1] } : undefined);
      L(`API ${met} ${cam} -> ${r.status} ${JSON.stringify(r.json)?.slice(0, 200)}`);
    }
  });
}
