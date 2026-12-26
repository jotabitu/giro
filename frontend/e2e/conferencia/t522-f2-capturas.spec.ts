// Temporário (T-522 F2): capturas claro e escuro, 1440 e 390. Não entra no commit.
import path from "node:path";
import { writeFileSync, mkdirSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { SENHA } from "../suporte/tela";

const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-522");
const CSV = path.resolve(process.cwd(), "test-results/veiculos-t522.csv");
let ultimo = "";
const VS = [
  { larg: 1440, alt: 900, nome: "desktop", movel: false },
  { larg: 390, alt: 844, nome: "celular", movel: true },
];

test("capturas", async ({ browser, baseURL }) => {
  test.setTimeout(10 * 60_000);
  mkdirSync(PASTA, { recursive: true });
  mkdirSync(path.dirname(CSV), { recursive: true });
  writeFileSync(CSV, ["placa;chassi;marca;modelo;ano_fabricacao;ano_modelo;cor;km", "QXA4B21;9C2KC2210PR004411;Honda;Pop 110i;2024;2024;Branca;1200", "QXA4B22;9C2KC2210PR004412;Honda;Pop 110i;2024;2024;Preta;900", "QXA4B23;9BRBLWHE8L0000001;Renault;Kwid;2023;2024;Prata;15000"].join("\n"));
  for (const v of VS) {
    for (const tema of ["claro", "escuro"]) {
    const login = await browser.newContext({ baseURL, locale: "pt-BR", viewport: { width: v.larg, height: v.alt } });
    const p0 = await login.newPage();
    await p0.goto("/entrar");
    await p0.locator("input[name=email]").fill("mariana@motorapida.com.br");
    await p0.locator("input[name=senha]").fill(SENHA);
    await p0.getByRole("button", { name: "Entrar", exact: true }).click();
    let codigo = execFileSync("docker", ["exec", "giro-backend-1", "python", "manage.py", "seed_moto_rapida", "--codigo", "mariana@motorapida.com.br"], { encoding: "utf8" }).trim().split(/\s+/).pop()!;
    if (ultimo === codigo) {
      await new Promise((r) => setTimeout(r, 31_000));
      codigo = execFileSync("docker", ["exec", "giro-backend-1", "python", "manage.py", "seed_moto_rapida", "--codigo", "mariana@motorapida.com.br"], { encoding: "utf8" }).trim().split(/\s+/).pop()!;
    }
    ultimo = codigo;
    await p0.getByLabel("Dígito 1 de 6").click();
    await p0.keyboard.type(codigo);
    await p0.getByRole("button", { name: "Entrar", exact: true }).click();
    await expect(p0).toHaveURL(/\/inicio/, { timeout: 30_000 });
    const estado = await login.storageState();
    await login.close();
      const ctx = await browser.newContext({ baseURL, storageState: estado, locale: "pt-BR", viewport: { width: v.larg, height: v.alt }, isMobile: v.movel, hasTouch: v.movel, deviceScaleFactor: v.movel ? 2 : 1 });
      const marcar = async (p: import("@playwright/test").Page) => p.evaluate((t) => document.documentElement.setAttribute("data-theme", t), tema === "claro" ? "light" : "dark");
      const tirar = async (p: import("@playwright/test").Page, nome: string) => {
        await marcar(p);
        await p.waitForTimeout(500);
        await p.screenshot({ path: path.join(PASTA, `app-${nome}-${v.nome}-${tema}.png`), fullPage: true });
      };
      const p = await ctx.newPage();
      await p.goto("/admin/precos");
      await p.getByRole("heading", { name: "Extras da locação" }).waitFor();
      await p.waitForTimeout(1500);
      if (await p.getByText("Nenhum extra cadastrado.").count()) {
        for (const [nome, valor] of [["Capacete extra", "3,00"], ["Baú traseiro", "2,00"], ["Proteção contra roubo e furto", "6,00"], ["Condutor adicional", "4,00"]]) {
          await p.getByRole("button", { name: "Novo extra" }).click();
          const d = p.getByRole("dialog");
          await d.getByLabel("Nome").fill(nome!);
          await d.getByLabel("Valor").fill(valor!);
          await d.getByRole("button", { name: "Salvar extra" }).click();
          await d.waitFor({ state: "detached" });
        }
      }
      await p.getByText("Capacete extra").first().waitFor();
      await tirar(p, "extras");
      await p.getByRole("button", { name: "Novo extra" }).click();
      await p.getByRole("dialog").waitFor();
      await tirar(p, "extras-novo");
      await p.keyboard.press("Escape");
      await p.goto("/admin/configuracoes");
      await p.waitForLoadState("networkidle");
      await tirar(p, "configuracoes");
      await p.goto("/implantacao/ramo");
      await p.waitForLoadState("networkidle");
      await tirar(p, "assistente-7-passos");
      await p.goto("/implantacao/importar");
      await p.waitForLoadState("networkidle");
      if (await p.getByLabel("Filial dos veículos").count()) {
        await p.getByLabel("Filial dos veículos").selectOption({ index: 1 });
        await p.locator("input[type=file]").first().setInputFiles(CSV);
      }
      await p.getByText("Veículo de cada modelo").first().waitFor({ timeout: 30_000 });
      await tirar(p, "importar-veiculo-por-modelo");
      await ctx.close();
    }
  }
});
