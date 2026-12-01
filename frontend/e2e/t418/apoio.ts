import { type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdirSync, appendFileSync } from "node:fs";

export const PASTA = "../tarefas/handoffs/anexos/T-418/qa";
mkdirSync(PASTA, { recursive: true });
export const log = (arq: string, s: string) => { appendFileSync(`${PASTA}/${arq}`, s + "\n"); console.log(s); };

export function codigoDe(email: string): string {
  return execFileSync("docker", ["compose", "-p", "giro", "exec", "-T", "backend", "python", "manage.py", "seed_moto_rapida", "--codigo", email], { cwd: "C:/Users/Jota/Documents/giro" }).toString().trim().slice(-6);
}

const tokens = new WeakMap<Page, string>();

export async function entrar(page: Page, quem: string) {
  const email = `${quem}@motorapida.com.br`;
  await page.context().clearCookies();
  page.on("request", (r) => { const a = r.headers()["authorization"]; if (a?.startsWith("Bearer ")) tokens.set(page, a); });
  await page.goto("/entrar");
  await page.locator("input[name=email]").fill(email);
  await page.locator("input[name=senha]").fill("giro-dev-2026");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  if (quem === "mariana" || quem === "lucia") {
    await page.getByLabel("Dígito 1 de 6").click();
    await page.keyboard.type(codigoDe(email));
    await page.getByRole("button", { name: "Entrar", exact: true }).click();
  }
  await page.waitForURL(/\/inicio/, { timeout: 30000 });
  await page.waitForLoadState("networkidle").catch(() => {});
}

/** Chamada à API com o token da sessão da página, feita dentro do navegador (o Node não resolve *.localhost). */
export async function api(page: Page, metodo: "GET" | "POST" | "PATCH", caminho: string, corpo?: unknown): Promise<{ status: number; json: any; tipo: string | null; tamanho: number }> {
  const r = await chamar(page, metodo, caminho, corpo);
  if (r.status !== 401) return r;
  await page.reload(); await page.waitForLoadState("networkidle").catch(() => {}); await page.waitForTimeout(1000);
  return chamar(page, metodo, caminho, corpo);
}

async function chamar(page: Page, metodo: string, caminho: string, corpo?: unknown) {
  const auth = tokens.get(page) ?? "";
  return page.evaluate(async ({ metodo, caminho, corpo, auth }) => {
    const r = await fetch(`/api${caminho}`, { method: metodo, headers: { authorization: auth, "content-type": "application/json" }, body: corpo === undefined ? undefined : JSON.stringify(corpo) });
    const texto = await r.text();
    let json: any = null;
    try { json = JSON.parse(texto); } catch { /* arquivo ou vazio */ }
    return { status: r.status, json, tipo: r.headers.get("content-type"), tamanho: texto.length };
  }, { metodo, caminho, corpo, auth });
}

export const corpo = async (page: Page) => (await page.locator("body").innerText()).replace(/\n{2,}/g, "\n");
