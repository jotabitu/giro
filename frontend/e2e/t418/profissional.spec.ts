import { test } from "@playwright/test";
import { entrar, api, corpo, log, PASTA } from "./apoio";

// Fluxos do Profissional com a Bruna (CA-418-05, 06, 07, 08). Só leitura: nada é gravado.
test("bruna: mostrar ao cliente, PDF de um e de vários, barra", async ({ page }, info) => {
  const larg = info.project.name === "desktop" ? "1440" : "390";
  const L = (s: string) => log("_profissional.log", `[${larg}] ${s}`);
  await entrar(page, "bruna");
  await page.goto("/vendas/vitrine");
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(1500);
  const t0 = await corpo(page);
  L(`barra inicial: ${/Escolha veículos para mandar juntos/.test(t0)}; Enviar link? ${/Enviar link/.test(t0)}; Ver site? ${/Ver site/.test(t0)}; Configurar vitrine? ${/Configurar vitrine/.test(t0)}; No site? ${/No site/.test(t0)}; Destacar? ${/Destacar/.test(t0)}; Vitrine publicada? ${/Vitrine publicada/.test(t0)}`);
  const cartao = (placa: string) => page.locator("article, li, div").filter({ hasText: placa }).filter({ has: page.getByRole("button", { name: "PDF" }) }).last();

  // Mostrar ao cliente: PVE e PVG
  for (const placa of ["PVE-1A07", "PVG-3C29"]) {
    await cartao(placa).getByRole("button", { name: "Mostrar ao cliente" }).click();
    await page.waitForTimeout(1200);
    L(`mostrar ${placa}: ${(await corpo(page)).split("\n").filter((l) => /Fechar|Este veículo|R\$|km|Honda|Yamaha|20\d\d|PV[EG]/.test(l)).slice(-12).join(" | ")}`);
    await page.screenshot({ path: `${PASTA}/mostrar-${placa}-${larg}.png` });
    const sig = page.getByRole("button", { name: /Pr[óo]xima|Seguinte|próxima foto/i });
    if (await sig.count()) { await sig.first().click(); await page.waitForTimeout(600); await page.screenshot({ path: `${PASTA}/mostrar-${placa}-lateral-${larg}.png` }); }
    await page.getByRole("button", { name: "Fechar" }).first().click();
    await page.waitForTimeout(500);
  }

  // PDF de um
  for (const placa of ["PVE-1A07", "PVG-3C29"]) {
    const [dl] = await Promise.all([page.waitForEvent("download"), cartao(placa).getByRole("button", { name: "PDF" }).click()]);
    const arq = `${PASTA}/pdf-${placa}-${larg}.pdf`;
    await dl.saveAs(arq);
    await page.waitForTimeout(600);
    L(`PDF ${placa}: arquivo ${dl.suggestedFilename()}; aviso: ${(await corpo(page)).split("\n").filter((l) => /baixado/.test(l)).join(" | ")}`);
  }

  // Vários
  for (const placa of ["PVE-1A07", "PVF-2B18", "PVG-3C29"]) await cartao(placa).getByText("Escolher").click();
  await page.waitForTimeout(400);
  const t1 = await corpo(page);
  L(`barra com 3: ${(t1.match(/\d+ escolhidos?/) ?? ["(sem)"])[0]}; Enviar link? ${/Enviar link/.test(t1)}`);
  await page.screenshot({ path: `${PASTA}/escolhidos-profissional-${larg}.png` });
  const [dl] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Baixar PDF" }).click()]);
  await dl.saveAs(`${PASTA}/pdf-varios-${larg}.pdf`);
  await page.waitForTimeout(600);
  L(`PDF vários: ${dl.suggestedFilename()}; aviso: ${(await corpo(page)).split("\n").filter((l) => /baixado/.test(l)).join(" | ")}`);
  await page.reload(); await page.waitForLoadState("networkidle").catch(() => {}); await page.waitForTimeout(1200);
  L(`depois de recarregar: ${/Escolha veículos para mandar juntos/.test(await corpo(page))}`);

  // Rotas de controle recusadas
  for (const [m, c, b] of [["POST", "/vendas/vitrine/publicacao/", { publicada: false }], ["POST", "/vendas/vitrine/veiculos/112/no-site/", { no_site: true }], ["POST", "/vendas/vitrine/veiculos/112/destacar/", {}], ["PATCH", "/vendas/vitrine/", { titulo: "x" }], ["POST", "/vendas/mostruario/selecao/", { veiculos: [112] }]] as const) {
    const r = await api(page, m as any, c, b);
    L(`API ${m} ${c} -> ${r.status} ${r.json?.codigo ?? ""}`);
  }
});
