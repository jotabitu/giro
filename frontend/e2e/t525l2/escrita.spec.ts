import { test, type Page } from "@playwright/test";
import { OUT, corpo, pronto, entrar, codigo } from "./util";
const corte = (s: string) => s.replace(/^.*?Sair \| /, "").slice(0, 1600);
test("escrita", async ({ browser }) => {
  const { page } = await entrar(browser);
  const shot = (n: string) => page.screenshot({ path: `${OUT}/${n}.png`, fullPage: true });
  const ler = async (rot: string) => { await page.waitForTimeout(2500); console.log(`### ${rot} :: ${corte(await corpo(page))}`); };
  // clica no botão e, se pedir 2 etapas, informa o código
  async function enviar(botao: RegExp | string, rot: string) {
    await page.getByRole("button", { name: botao }).last().click();
    await page.waitForTimeout(2500);
    if (await page.locator(".wl-otp input").count()) {
      console.log(`2ETAPAS em ${rot}`);
      const c = await codigo();
      await page.locator(".wl-otp input").first().click(); await page.keyboard.type(c);
      const b = page.getByRole("button", { name: /confirmar|continuar|enviar|verificar/i }).last();
      if (await b.count()) await b.click(); else await page.keyboard.press("Enter");
      await page.waitForTimeout(3500);
    }
  }
  const passo = async (rot: string, fn: () => Promise<void>) => { try { await fn(); } catch (e) { console.log(`### FALHOU ${rot} :: ${String(e).slice(0, 300)}`); await shot(`falha-${rot}`).catch(() => {}); } };
  // navegação só por clique dentro do app: recarregar perde a 2ª etapa recente (o access fica em memória)
  const NOMES: Record<string,string> = { "2":"Moto Rápida","3":"Pedalada","4":"Roda Vida","5":"Vento Sul","6":"Estrada Fácil" };
  const ACAO: Record<string,string> = { "mudar-plano":"Mudar plano","estender-teste":"Estender teste","suspender":"Suspender" };
  const ir = async (u: string) => {
    const side = (n: RegExp) => page.locator("nav a, aside a").filter({ hasText: n }).first();
    let m;
    if ((m = u.match(new RegExp("^/empresas/([0-9])(?:/([a-z-]+))?$")))) {
      await side(/^Empresas/).click(); await page.waitForTimeout(1500);
      await page.locator("tr", { hasText: NOMES[m[1]] }).getByRole("link", { name: /Abrir/ }).click(); await page.waitForTimeout(1500);
      if (m[2]) { await page.getByRole("link", { name: ACAO[m[2]], exact: true }).first().click(); await page.waitForTimeout(1500); }
    } else if (u === "/empresas/nova") { await side(/^Empresas/).click(); await page.waitForTimeout(1500); await page.getByRole("link", { name: "Criar empresa" }).first().click(); await page.waitForTimeout(1500); }
    else if (u === "/empresas") { await side(/^Empresas/).click(); await page.waitForTimeout(1500); }
    else if (u === "/cobranca") { await side(/^Cobrança das assinaturas/).click(); await page.waitForTimeout(1500); }
    else if (u === "/cobranca/7") { await side(/^Cobrança das assinaturas/).click(); await page.waitForTimeout(1500); await page.locator("tr", { hasText: "Vento Sul" }).getByRole("link", { name: /FAT-/ }).click(); await page.waitForTimeout(1500); }
    else throw new Error("ir sem rota " + u);
  };

  await passo("vento-sul-plano", async () => {
    await ir("/empresas/5/mudar-plano");
    await page.getByText("Profissional", { exact: true }).first().click(); await page.waitForTimeout(1500);
    await ler("vento-sul-simulacao");
    await page.getByLabel("Motivo").fill("Pediu para testar vendas"); await shot("vento-sul-antes");
    await enviar(/mudar para/i, "vento-sul-plano"); await ler("vento-sul-plano-depois");
    await ir("/cobranca/7"); await ler("vento-sul-fatura");
  });
  await passo("pedalada-plano", async () => {
    await ir("/empresas/3/mudar-plano");
    await page.getByText("Profissional", { exact: true }).first().click(); await page.waitForTimeout(1500);
    await ler("pedalada-simulacao"); await shot("pedalada-antes");
    await page.getByLabel("Motivo").fill("Passou do limite"); 
    await enviar(/mudar para/i, "pedalada-plano"); await ler("pedalada-plano-depois"); await shot("pedalada-depois");
    await ir("/cobranca"); await ler("cobranca-apos-pedalada");
  });
  await passo("moto-ciclo", async () => {
    await ir("/empresas/2/mudar-plano");
    await page.getByText("Anual", { exact: true }).first().click(); await page.waitForTimeout(1500);
    await ler("moto-ciclo-simulacao");
    await page.getByLabel("Motivo").fill("Pediu o anual"); 
    await enviar(/mudar|agendar|ciclo/i, "moto-ciclo"); await ler("moto-ciclo-depois"); await shot("moto-ciclo-depois");
    await ir("/empresas/2/mudar-plano"); await ler("moto-ciclo-reaberto");
    await page.getByText("Mensal", { exact: true }).first().click(); await page.waitForTimeout(1500);
    await ler("moto-desfazer-simulacao");
    await page.getByLabel("Motivo").fill("Voltou atrás");
    await enviar(/mudar|desfazer|ciclo|manter/i, "moto-desfazer"); await ler("moto-desfazer-depois");
  });
  await passo("moto-estender", async () => {
    await ir("/empresas/2/estender-teste");
    await page.getByLabel("Detalhe").fill("QA T-525 estender 7 dias");
    await enviar(/estender 7/i, "moto-estender"); await ler("moto-estender-depois"); await shot("moto-estender-depois");
  });
  await passo("roda-nome-errado", async () => {
    await ir("/empresas/4/suspender");
    await page.getByText("Inadimplência", { exact: true }).first().click();
    await page.getByLabel("Detalhe").fill("QA T-525 suspensão");
    await page.getByLabel("Digite o nome da empresa para confirmar").fill("Roda Vid");
    await enviar(/suspender empresa/i, "roda-nome-errado"); await ler("roda-nome-errado"); await shot("roda-nome-errado");
  });
  await passo("roda-suspende", async () => {
    await page.getByLabel("Digite o nome da empresa para confirmar").fill("Roda Vida Locações");
    await enviar(/suspender empresa/i, "roda-suspende"); await ler("roda-suspende-depois"); await shot("roda-suspende-depois");
    await ir("/empresas/4"); await ler("roda-detalhe-suspensa");
  });
  await passo("estrada-suspende-reativa", async () => {
    await ir("/empresas/6/suspender");
    await page.getByText("Uso indevido", { exact: true }).first().click();
    await page.getByLabel("Detalhe").fill("QA T-525 uso indevido");
    await page.getByLabel("Digite o nome da empresa para confirmar").fill("Estrada Fácil Aluguel");
    await enviar(/suspender empresa/i, "estrada-suspende"); await ler("estrada-suspensa"); await shot("estrada-suspensa");
    await ir("/empresas/6"); await ler("estrada-detalhe-suspensa");
    await page.getByRole("button", { name: /reativar/i }).first().click().catch(async () => { await page.getByText("Reativar").first().click(); });
    await page.waitForTimeout(1500); await ler("estrada-reativar-dialogo"); await shot("estrada-reativar-dialogo");
  });
  await passo("criar-empresa", async () => {
    await ir("/empresas/nova");
    await page.getByLabel("CNPJ").fill("11222333000181");
    await page.getByLabel("Razão social").fill("Motos Litoral Ltda");
    await page.getByLabel("Nome fantasia").fill("Motos Litoral");
    await page.getByLabel("Cidade").fill("Natal"); await page.getByLabel("UF", { exact: true }).fill("RN");
    await page.getByLabel("Endereço no Giro").fill("motoslitoral");
    await page.getByLabel("Nome", { exact: true }).fill("Fernanda Lima");
    await page.getByLabel("E-mail", { exact: true }).fill("fernanda@motoslitoral.com.br");
    await page.getByLabel("Celular").fill("84999990000");
    await page.getByLabel("Aceita mensagens pelo WhatsApp").check().catch(() => page.locator("input[type=checkbox]").first().check());
    await page.getByText("Profissional", { exact: true }).first().click(); await shot("criar-empresa-antes");
    await enviar(/criar e enviar convite/i, "criar-empresa"); await ler("criar-empresa-depois"); await shot("criar-empresa-depois");
    await ir("/empresas"); await ler("empresas-apos-criar");
  });
});
