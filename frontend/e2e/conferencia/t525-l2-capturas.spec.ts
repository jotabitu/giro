import { test, type Page } from "@playwright/test";
import { existsSync, readFileSync, statSync } from "node:fs";

// Conferência manual do #815 (leva 2) contra a stack com o #818. Não entra no PR.
const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3000";
const ARQUIVO_DO_CODIGO = "C:/Users/Jota/AppData/Local/Temp/claude/f6b9e92c16d7df0e/5f3cea33-d9d0-41a3-a10a-d760aa0b840d/scratchpad/codigo-l2.txt";
const REFS = "file:///C:/Users/Jota/Documents/giro-frontend/docs/telas/html";

async function codigoNovo(pagina: Page, desde: number): Promise<string> {
  for (;;) {
    await pagina.waitForTimeout(1500);
    if (existsSync(ARQUIVO_DO_CODIGO) && statSync(ARQUIVO_DO_CODIGO).mtimeMs > desde) {
      const c = readFileSync(ARQUIVO_DO_CODIGO, "utf8").replace(/\D/g, "");
      if (c.length === 6) return c;
    }
  }
}
/** Clica e, se a API pedir 2 etapas recentes (403), digita o código novo no diálogo e deixa a tela repetir o pedido. */
async function enviar(p: Page, clicar: () => Promise<void>) {
  await clicar();
  const dialogo = p.getByRole("dialog", { name: "Código de verificação" });
  try {
    await dialogo.waitFor({ timeout: 6000 });
  } catch {
    return;
  }
  console.log("PRONTO PARA O CODIGO (reconfirmar)", ARQUIVO_DO_CODIGO);
  await p.getByLabel("Dígito 1 de 6").click();
  await p.keyboard.type(await codigoNovo(p, Date.now()));
  await dialogo.getByRole("button", { name: "Confirmar" }).click();
}
/** Navega dentro do app (sem recarregar): recarregar perde o access em memória e a reconfirmação das 2 etapas. */
async function ir(p: Page, caminho: string) {
  const ok = await p.evaluate((c) => {
    const roteador = (window as unknown as { next?: { router?: { push: (u: string) => void } } }).next?.router;
    if (!roteador) return false;
    roteador.push(c);
    return true;
  }, caminho);
  if (!ok) throw new Error("window.next.router indisponível");
  await p.waitForURL(`${BASE}${caminho}`, { timeout: 30_000 });
}
/** CNPJ válido novo (os dígitos verificadores calculados), para não esbarrar numa empresa criada por uma rodada anterior. */
function cnpjNovo(): string {
  const base = Array.from({ length: 8 }, () => Math.floor(Math.random() * 10)).concat([0, 0, 0, 1]);
  const dv = (n: number[]) => {
    const pesos = n.length === 12 ? [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] : [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
    const r = n.reduce((s, d, i) => s + d * pesos[i], 0) % 11;
    return r < 2 ? 0 : 11 - r;
  };
  const d1 = dv(base);
  const d2 = dv([...base, d1]);
  return [...base, d1, d2].join("");
}
const CNPJ_NOVO = cnpjNovo();
const SUFIXO = String(Date.now()).slice(-4);
const foto = (p: Page, nome: string) => p.screenshot({ path: `${SAIDA}/${nome}.png`, fullPage: true });
const texto = async (p: Page) => (await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 900);
async function passo(nome: string, f: () => Promise<void>, p: Page) {
  try {
    await f();
    console.log("OK", nome);
  } catch (e) {
    console.log("FALHOU", nome, String(e).split("\n")[0]);
    await foto(p, `l2-ERRO-${nome}`).catch(() => {});
  }
}

test("referências da leva 2", async ({ browser }) => {
  for (const [nome, arq, w, h] of [
    ["empresa-nova", "Plat-Empresa-Nova-Desktop", 1440, 1250],
    ["mudar-plano", "Plat-Mudar-Plano-Desktop", 1440, 1250],
    ["estender-teste", "Plat-Estender-Teste-Desktop", 1440, 1250],
    ["suspender", "Plat-Suspender-Desktop", 1440, 1250],
    ["acoes-celular", "Plat-Empresa-Acoes-Mobile", 390, 844],
  ] as const) {
    const p = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage();
    await p.goto(`${REFS}/${arq}.dc.html`);
    await p.waitForTimeout(1500);
    await p.screenshot({ path: `${SAIDA}/l2-ref-${nome}.png` });
    await p.close();
  }
});

test("telas da leva 2 com a API real", async ({ browser }) => {
  test.setTimeout(30 * 60_000);
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  p.on("response", (r) => r.url().includes("/api/plataforma/") && r.request().method() !== "GET" && console.log("RESP", r.request().method(), r.status(), r.url().split("/api/")[1]));

  for (const r of ["/", "/empresas", "/empresas/nova", "/entrar"]) {
    await p.goto(`${BASE}${r}`);
    await p.waitForURL(/\/entrar/, { timeout: 120_000 });
  }
  await p.getByLabel("E-mail da equipe").fill("dono@giro.example");
  await p.getByLabel("Senha").fill("giro-dev-2026");
  await p.getByLabel("Dígito 1 de 6").click();
  console.log("PRONTO PARA O CODIGO", ARQUIVO_DO_CODIGO);
  await p.keyboard.type(await codigoNovo(p, Date.now()));
  await p.getByRole("button", { name: "Entrar no painel" }).click();
  await p.waitForSelector("text=Precisam de você", { timeout: 120_000 });

  // Ids pelas linhas da lista.
  await ir(p, `/empresas`);
  await p.waitForSelector("text=Moto Rápida");
  const ids: Record<string, string> = {};
  for (const nome of ["Moto Rápida", "Roda Vida", "Vento Sul", "Pedalada"]) {
    const href = await p.locator("tr", { hasText: nome }).first().getByRole("link", { name: "Abrir" }).getAttribute("href");
    ids[nome] = href?.split("/").pop() ?? "";
  }
  console.log("IDS", JSON.stringify(ids));
  const MR = ids["Moto Rápida"];

  // CA-525-12 e 13: criar empresa.
  await passo("nova-form", async () => {
    await ir(p, `/empresas`);
    await p.getByRole("link", { name: "Criar empresa" }).click();
    await p.waitForSelector("text=3 · Plano");
    await p.getByLabel("CNPJ").fill(CNPJ_NOVO);
    await p.waitForTimeout(2500);
    console.log("CNPJ novo ->", await p.getByLabel("Razão social").inputValue(), "|", await p.getByLabel("Nome fantasia").inputValue());
    await p.getByLabel("Razão social").fill("Motos Litoral Ltda");
    await p.getByLabel("Nome fantasia").fill("Motos Litoral");
    await p.getByLabel("Cidade").fill("Natal");
    await p.getByLabel("UF").fill("RN");
    await p.waitForTimeout(1500);
    await p.getByLabel("Nome", { exact: true }).fill("Fernanda Lima");
    await p.getByLabel("E-mail").fill("fernanda@motoslitoral.com.br");
    await p.getByLabel("Celular").fill("84997312088");
    await p.getByLabel("Aceita mensagens pelo WhatsApp").check();
    console.log("ENDERECO", await p.getByLabel("Endereço no Giro").inputValue());
    console.log("PLANOS", (await p.getByRole("radiogroup", { name: "Plano" }).innerText()).replace(/\s+/g, " "));
    await foto(p, "l2-nova-desktop");
  }, p);
  await passo("nova-recusas", async () => {
    await p.getByLabel("Endereço no Giro").fill("motorapida");
    await p.waitForTimeout(1500);
    console.log("END EM USO:", (await p.locator("form").innerText()).match(/Este endere[^\n]*/)?.[0]);
    await p.getByLabel("Endereço no Giro").fill("admin");
    await p.waitForTimeout(1500);
    console.log("END ADMIN:", (await p.locator("form").innerText()).match(/Este endere[^\n]*|Use de[^\n]*/)?.[0]);
    await p.getByLabel("Endereço no Giro").fill("Moto_Rapida");
    await p.waitForTimeout(1500);
    console.log("END INVALIDO:", (await p.locator("form").innerText()).match(/Use de[^\n]*|Este endere[^\n]*/)?.[0]);
    await foto(p, "l2-nova-recusa-endereco-desktop");
    const c = p.getByLabel("CNPJ");
    await c.fill("12345678000195");
    await p.waitForTimeout(2500);
    console.log("CNPJ EM USO:", (await p.locator("form").innerText()).match(/Este CNPJ[^\n]*/)?.[0]);
    await p.getByLabel("Endereço no Giro").fill(`motoslitoral${SUFIXO}`);
    await c.fill(CNPJ_NOVO);
    await p.waitForTimeout(2500);
  }, p);
  await passo("nova-criar", async () => {
    await enviar(p, () => p.getByRole("button", { name: "Criar e enviar convite" }).click());
    await p.waitForURL(/\/empresas\/\d+$/, { timeout: 90_000 });
    await p.waitForSelector("text=Empresa criada");
    console.log("CRIADA ->", await texto(p));
    ids["Motos Litoral"] = p.url().split("/").pop() ?? "";
    await foto(p, "l2-nova-criada-detalhe-desktop");
  }, p);

  // CA-525-18: estender o teste da Moto Rápida.
  await passo("estender", async () => {
    await ir(p, `/empresas/${MR}/estender-teste`);
    await p.waitForSelector("text=+ 7 dias");
    console.log("ESTENDER:", (await p.locator("form").innerText()).replace(/\s+/g, " "));
    await p.getByLabel("Detalhe").fill("Esperando a planilha de clientes do sistema antigo.");
    await foto(p, "l2-estender-desktop");
    await enviar(p, () => p.getByRole("button", { name: "Estender 7 dias" }).click());
    await p.waitForURL(new RegExp(`/empresas/${MR}$`), { timeout: 60_000 });
    await p.waitForSelector("text=Teste estendido até");
    console.log("ESTENDIDO ->", await texto(p));
    await foto(p, "l2-estender-detalhe-desktop");
  }, p);

  // CA-525-14 a 17: mudar plano e ciclo.
  await passo("mudar-plano", async () => {
    await ir(p, `/empresas/${MR}/mudar-plano`);
    await p.waitForSelector("text=Ciclo");
    await p.waitForTimeout(1500);
    console.log("MUDAR PLANO:", (await p.locator("form").innerText()).replace(/\s+/g, " "));
    await foto(p, "l2-mudar-plano-desktop");
    await p.getByRole("radio", { name: /Anual/ }).click();
    await p.waitForTimeout(2000);
    console.log("SIMULADO ANUAL:", (await p.locator("form").innerText()).replace(/\s+/g, " "));
    await p.getByLabel("Motivo").fill("Pediu o plano anual na conversa de 07 out.");
    await foto(p, "l2-mudar-plano-anual-desktop");
    await enviar(p, () => p.getByRole("button", { name: /Mudar para o anual/ }).click());
    await p.waitForURL(new RegExp(`/empresas/${MR}$`), { timeout: 60_000 });
    await p.waitForTimeout(1000);
    console.log("MUDOU ->", await texto(p));
    await foto(p, "l2-mudar-plano-detalhe-desktop");
  }, p);

  // CA-525-19: suspender (Moto Rápida, uso indevido) e CA-525-21a: reativar.
  await passo("suspender", async () => {
    await ir(p, `/empresas/${MR}/suspender`);
    await p.waitForSelector("text=Digite o nome da empresa");
    console.log("SUSPENDER:", (await p.locator("form").innerText()).replace(/\s+/g, " "));
    await p.getByLabel("Detalhe").fill("Uso do sistema fora dos termos, conferido com a responsável.");
    await p.getByLabel("Digite o nome da empresa para confirmar").fill("Moto Errada");
    await enviar(p, () => p.getByRole("button", { name: "Suspender empresa" }).click());
    await p.waitForSelector("text=O nome digitado não confere");
    await foto(p, "l2-suspender-nome-errado-desktop");
    await p.getByLabel("Digite o nome da empresa para confirmar").fill("Moto Rápida");
    await foto(p, "l2-suspender-desktop");
    await enviar(p, () => p.getByRole("button", { name: "Suspender empresa" }).click());
    await p.waitForURL(new RegExp(`/empresas/${MR}$`), { timeout: 60_000 });
    await p.waitForSelector("text=Empresa suspensa");
    console.log("SUSPENSA ->", await texto(p));
    await foto(p, "l2-suspensa-detalhe-desktop");
  }, p);
  await passo("reativar", async () => {
    await p.getByRole("button", { name: "Reativar" }).first().click();
    await p.waitForSelector("text=Reativar empresa");
    await p.getByRole("button", { name: "Reativar empresa" }).click();
    await p.waitForSelector("text=Escreva o motivo.");
    await p.getByLabel("Motivo").fill("Uso indevido resolvido com a empresa em 08 out.");
    await foto(p, "l2-reativar-dialogo-desktop");
    await enviar(p, () => p.getByRole("button", { name: "Reativar empresa" }).click());
    await p.waitForSelector("text=Empresa reativada.");
    console.log("REATIVADA ->", await texto(p));
    await foto(p, "l2-reativada-detalhe-desktop");
  }, p);

  // Roda Vida (inadimplente): sem Mudar plano; suspender oferece inadimplência; recusas no detalhe.
  await passo("roda-vida", async () => {
    await ir(p, `/empresas/${ids["Roda Vida"]}`);
    await p.waitForSelector("text=Roda Vida");
    console.log("RODA VIDA ->", await texto(p));
    await foto(p, "l2-roda-vida-detalhe-desktop");
    await ir(p, `/empresas/${ids["Roda Vida"]}/suspender`);
    await p.waitForSelector("text=Digite o nome da empresa");
    console.log("RODA VIDA SUSPENDER:", (await p.locator("form").innerText()).replace(/\s+/g, " ").slice(0, 500));
  }, p);

  // Celular.
  await passo("celular", async () => {
    const m = await (await browser.newContext({ viewport: { width: 390, height: 844 } })).newPage();
    await m.context().addCookies(await ctx.cookies());
    await m.goto(`${BASE}/empresas/${MR}`);
    await m.waitForTimeout(500);
    if (m.url().includes("/entrar")) throw new Error("sem sessão no celular (access fica em memória)");
  }, p);
  await passo("celular-mesma-sessao", async () => {
    await p.setViewportSize({ width: 390, height: 844 });
    await ir(p, `/empresas/${MR}`);
    await p.waitForTimeout(1500);
    await p.getByRole("button", { name: "Ações" }).click();
    await p.waitForTimeout(500);
    await foto(p, "l2-acoes-celular");
    await p.keyboard.press("Escape");
    for (const [rota, nome] of [["mudar-plano", "mudar-plano"], ["estender-teste", "estender"], ["suspender", "suspender"]] as const) {
      await ir(p, `/empresas/${MR}/${rota}`);
      await p.waitForTimeout(2500);
      await foto(p, `l2-${nome}-celular`);
    }
    await ir(p, `/empresas/nova`);
    await p.waitForSelector("text=3 · Plano");
    await foto(p, "l2-nova-celular");
  }, p);
});
