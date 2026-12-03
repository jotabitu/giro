import { test } from "@playwright/test";
import { entrar, api, corpo, log, PASTA } from "./apoio";

// Completo, só leitura (CA-418-01 a 11, 20): nada é gravado. O Enviar link só copia para a área de transferência.
const LOG = "_completo.log";
for (const quem of ["mariana", "rodrigo", "bruna"]) {
  test(`completo ${quem}`, async ({ page, context }, info) => {
    const larg = info.project.name === "desktop" ? "1440" : "390";
    const L = (s: string) => log(LOG, `[${larg}][${quem}] ${s}`);
    await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: "http://motorapida.localhost:3000" }).catch(() => {});
    await entrar(page, quem);
    const m = await api(page, "GET", "/vendas/mostruario/");
    const v = m.json?.veiculos ?? [];
    const proibido = JSON.stringify(m.json).match(/compra|custo|margem|fipe/i);
    L(`API ${m.status}: ${v.length} cartões; faixa=${JSON.stringify(m.json?.vitrine ?? null).slice(0, 400)}; campo proibido? ${proibido ? proibido[0] : "não"}`);
    L(`cartão PVF: ${JSON.stringify(v.find((x: any) => x.placa === "PVF-2B18")?.vitrine)} acoes=${JSON.stringify(v.find((x: any) => x.placa === "PVF-2B18")?.acoes)}`);
    L(`cartão PVG: acoes=${JSON.stringify(v.find((x: any) => x.placa === "PVG-3C29")?.acoes)}`);
    L(`ordem: ${v.map((x: any) => x.placa).join(",")}`);
    await page.goto("/vendas/vitrine");
    await page.waitForLoadState("networkidle").catch(() => {});
    await page.waitForTimeout(1500);
    const t = await corpo(page);
    L(`texto: Vitrine publicada? ${/Vitrine publicada/.test(t)}; faixa: ${(t.match(/\d+ de \d+ veículos[^\n]*/) ?? ["(sem)"])[0]}; endereço: ${(t.match(/\S*\/vitrine\b[^\n]*/) ?? ["(sem)"])[0]}; Configurar vitrine? ${/Configurar vitrine/.test(t)}; Ver site? ${/Ver site/.test(t)}; Fora do site: ${(t.match(/Fora do site/g) ?? []).length}; Em destaque: ${(t.match(/Em destaque/g) ?? []).length}; Destacar: ${(t.match(/Destacar/g) ?? []).length}; Enviar link: ${(t.match(/Enviar link/g) ?? []).length}; 'Este veículo não está no site': ${(t.match(/Este veículo não está no site/g) ?? []).length}`);
    await page.screenshot({ path: `${PASTA}/vitrine-completo-${quem}-${larg}.png`, fullPage: larg === "390" ? false : true });

    const cartao = (placa: string) => page.locator("article").filter({ hasText: placa }).first();
    if (quem === "bruna") {
      const lerClip = () => page.evaluate(() => navigator.clipboard.readText()).catch(() => "(sem leitura)");
      await cartao("PVF-2B18").getByRole("button", { name: "Enviar link" }).click();
      await page.waitForTimeout(800);
      L(`PVF link: aviso=${(await corpo(page)).split("\n").filter((l) => /Link copiado|Não deu para copiar/.test(l)).join(" | ")}; área=${await lerClip()}`);
      L(`PVG: Enviar link travado? ${await cartao("PVG-3C29").getByRole("button", { name: "Enviar link" }).isDisabled()}`);
      for (const placa of ["PVE-1A07", "PVF-2B18", "PVG-3C29"]) await cartao(placa).getByText("Escolher").click();
      await page.getByRole("button", { name: "Enviar link" }).first().click();
      await page.waitForTimeout(800);
      L(`3 escolhidos: aviso=${(await corpo(page)).split("\n").filter((l) => /Link copiado|Não deu para copiar/.test(l)).join(" | ")}; área=${await lerClip()}`);
      await page.screenshot({ path: `${PASTA}/link-varios-${larg}.png` });
      await cartao("PVE-1A07").getByText("Escolher").click(); await cartao("PVF-2B18").getByText("Escolher").click();
      await page.waitForTimeout(400);
      const bt = page.getByRole("button", { name: "Enviar link" }).first();
      await page.screenshot({ path: `${PASTA}/link-so-pvg-${larg}.png` });
      L(`barra: ${(await page.locator("section, header, div").filter({ hasText: /escolhido/ }).first().innerText()).replace(/\n+/g, " | ").slice(0, 300)}; descrição do botão: ${await bt.getAttribute("aria-describedby")} ${await bt.getAttribute("title")}`);
      L(`só PVG: travado? ${await bt.isDisabled()}; motivo: ${((await corpo(page)).match(/Nenhum dos escolhidos[^\n]*/) ?? ["(sem)"])[0]}`);
      for (const [mt, c, b] of [["POST", "/vendas/vitrine/publicacao/", { publicada: false }], ["POST", "/vendas/vitrine/veiculos/112/no-site/", { no_site: false }], ["POST", "/vendas/vitrine/veiculos/112/destacar/", {}], ["PATCH", "/vendas/vitrine/", { titulo: "x" }], ["GET", "/vendas/vitrine/", undefined]] as const) {
        const r = await api(page, mt as any, c, b);
        L(`API ${mt} ${c} -> ${r.status} ${r.json?.codigo ?? ""}`);
      }
    } else {
      await cartao("PVF-2B18").getByRole("button", { name: "Enviar link" }).click();
      await page.waitForTimeout(800);
      L(`PVF link: ${(await corpo(page)).split("\n").filter((l) => /Link copiado/.test(l)).join(" | ")}`);
      await page.getByRole("button", { name: "Configurar vitrine" }).click();
      await page.waitForTimeout(800);
      const inputs = await page.locator("section[aria-label='Configurar vitrine'] input, section[aria-label='Configurar vitrine'] textarea, section[aria-label='Configurar vitrine'] select").evaluateAll((e) => e.map((x: any) => `${x.name || x.id}=${x.type === "checkbox" ? x.checked : x.value}`));
      L(`configuração: ${inputs.join(" | ")}`);
      L(`config texto: ${(await page.locator("section[aria-label='Configurar vitrine']").innerText()).replace(/\n+/g, " | ")}`);
      await page.screenshot({ path: `${PASTA}/configurar-vitrine-${quem}-${larg}.png`, fullPage: true });
      const g = await api(page, "GET", "/vendas/vitrine/");
      L(`API GET vitrine ${g.status}: ${JSON.stringify(g.json).slice(0, 700)}`);
    }
  });
}
