// Temporário (T-418): capturas 1440 e 390. Não entra no commit.
import path from "node:path";
import { mkdirSync } from "node:fs";
import { expect, test, type Browser, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { SENHA } from "../suporte/tela";

const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-418");
let ultimo = "";
const VS = [
  { larg: 1440, alt: 900, nome: "desktop", movel: false },
  { larg: 390, alt: 844, nome: "celular", movel: true },
];
const SEM_COMPLETO = process.env.SEM_COMPLETO === "1";

async function entrar(browser: Browser, baseURL: string | undefined, email: string, v: (typeof VS)[number]) {
  const login = await browser.newContext({ baseURL, locale: "pt-BR", viewport: { width: v.larg, height: v.alt } });
  const p0 = await login.newPage();
  await p0.goto("/entrar");
  await p0.locator("input[name=email]").fill(email);
  await p0.locator("input[name=senha]").fill(SENHA);
  await p0.getByRole("button", { name: "Entrar", exact: true }).click();
  const pegar = () => execFileSync("docker", ["exec", "giro-backend-1", "python", "manage.py", "seed_moto_rapida", "--codigo", email], { encoding: "utf8" }).trim().split(/\s+/).pop()!;
  const pede = await p0.getByLabel("Dígito 1 de 6").waitFor({ timeout: 6_000 }).then(() => true, () => false);
  if (pede) {
    let codigo = pegar();
    if (ultimo === codigo) {
      await new Promise((r) => setTimeout(r, 31_000));
      codigo = pegar();
    }
    ultimo = codigo;
    await p0.getByLabel("Dígito 1 de 6").click();
    await p0.keyboard.type(codigo);
    await p0.getByRole("button", { name: "Entrar", exact: true }).click();
  }
  await expect(p0).toHaveURL(/\/inicio/, { timeout: 30_000 });
  const estado = await login.storageState();
  await login.close();
  return browser.newContext({ baseURL, storageState: estado, locale: "pt-BR", viewport: { width: v.larg, height: v.alt }, isMobile: v.movel, hasTouch: v.movel, deviceScaleFactor: v.movel ? 2 : 1 });
}

test("capturas", async ({ browser, baseURL }) => {
  test.setTimeout(10 * 60_000);
  mkdirSync(PASTA, { recursive: true });
  for (const v of VS) {
    const tirar = async (p: Page, nome: string) => {
      await p.waitForTimeout(600);
      await p.screenshot({ path: path.join(PASTA, `app-${nome}-${v.nome}.png`), fullPage: true });
    };
    const abrir = async (p: Page) => {
      await p.goto("/vendas/vitrine");
      await p.getByRole("heading", { name: "Vitrine", exact: true }).waitFor();
      await p.getByText("Carregando os veículos…").waitFor({ state: "detached" });
      await p.waitForTimeout(800);
    };
    if (SEM_COMPLETO) {
      const ctx = await entrar(browser, baseURL, "mariana@motorapida.com.br", v);
      const p = await ctx.newPage();
      await abrir(p);
      await tirar(p, "sem-completo");
      await ctx.close();
      continue;
    }
    const g = await entrar(browser, baseURL, "mariana@motorapida.com.br", v);
    const p = await g.newPage();
    await abrir(p);
    await tirar(p, "gerente");
    await p.getByRole("button", { name: "Configurar vitrine" }).click();
    await p.getByLabel("Etiqueta").waitFor();
    await p.waitForTimeout(800);
    await tirar(p, "gerente-config");
    await p.getByRole("button", { name: "Fechar configurações" }).click();
    await p.getByRole("button", { name: "Mostrar ao cliente" }).first().click();
    await p.getByRole("dialog").waitFor();
    await p.waitForTimeout(1500);
    await tirar(p, "mostrar-ao-cliente");
    await p.keyboard.press("Escape");
    await p.getByLabel(/^Escolher/).nth(0).check();
    await p.getByLabel(/^Escolher/).nth(1).check();
    await tirar(p, "varios-escolhidos");
    await g.close();

    const vend = await entrar(browser, baseURL, "bruna@motorapida.com.br", v);
    const pv = await vend.newPage();
    await abrir(pv);
    await tirar(pv, "vendedor");
    await vend.close();
  }
});
