// Temporário (T-503 resto): capturas do início do vendedor, do envio na Venda e da /proposta. Não entra no commit.
import path from "node:path";
import { test } from "@playwright/test";
import { SENHA } from "../suporte/tela";

const PASTA = path.resolve(process.cwd(), "../tarefas/handoffs/anexos/T-503/frontend");

test("capturas proposta", async ({ browser, baseURL }) => {
  test.setTimeout(8 * 60_000);
  const ctx = await browser.newContext({ baseURL, locale: "pt-BR", timezoneId: "America/Sao_Paulo" });
  const p = await ctx.newPage();
  await p.goto("/entrar");
  await p.locator("input[name=email]").fill("bruna@motorapida.com.br");
  await p.locator("input[name=senha]").fill(SENHA);
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  await p.waitForURL(/\/inicio/, { timeout: 60_000 });
  const tamanhos = [["desktop", 1440, 900], ["celular", 390, 844]] as const;
  for (const [nome, width, height] of tamanhos) {
    await p.setViewportSize({ width, height });
    await p.goto("/inicio");
    await p.getByText("Propostas para retornar").first().waitFor({ timeout: 120_000 });
    await p.waitForLoadState("networkidle");
    await p.screenshot({ path: path.join(PASTA, `vendedor-inicio-${nome}.png`), fullPage: true });
  }
  await p.setViewportSize({ width: 1440, height: 900 });
  await p.goto("/vendas/5");
  const urlVenda = p.url();
  await p.getByRole("button", { name: "Reenviar proposta" }).waitFor();
  p.on("response", async (r) => { if (r.url().includes("/api/")) console.log("RESP", r.request().method(), r.url(), r.status(), (await r.text().catch(() => "")).slice(0, 200)); });
  await p.getByRole("button", { name: "Reenviar proposta" }).click();
  await p.getByText(/Proposta enviada para|não tem e-mail/).first().waitFor({ timeout: 30_000 });
  await p.getByRole("button", { name: "Copiar link" }).click();
  const campo = p.getByLabel("Link gerado");
  await campo.waitFor({ timeout: 30_000 });
  const link = await campo.inputValue();
  for (const [nome, width, height] of tamanhos) {
    await p.setViewportSize({ width, height });
    await p.waitForTimeout(500);
    await p.screenshot({ path: path.join(PASTA, `venda-proposta-enviada-${nome}.png`), fullPage: true });
  }
  // Página pública, sem sessão.
  const anon = await browser.newContext({ baseURL, locale: "pt-BR", timezoneId: "America/Sao_Paulo" });
  const q = await anon.newPage();
  for (const [nome, width, height] of tamanhos) {
    await q.setViewportSize({ width, height });
    await q.goto(new URL(link).pathname + new URL(link).hash);
    await q.getByText("Baixar proposta").waitFor({ timeout: 30_000 });
    await q.screenshot({ path: path.join(PASTA, `proposta-publica-${nome}.png`), fullPage: true });
  }
  await q.goto("about:blank");
  await q.goto("/proposta#token-que-nao-existe");
  await q.getByText("Link não encontrado").first().waitFor({ timeout: 30_000 });
  for (const [nome, width, height] of tamanhos) {
    await q.setViewportSize({ width, height });
    await q.screenshot({ path: path.join(PASTA, `proposta-publica-link-nao-encontrado-${nome}.png`), fullPage: true });
  }
  console.log("VENDA", urlVenda);
  await ctx.close();
  await anon.close();
});
