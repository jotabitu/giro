// Temporário (T-542): entra com o código que o Orquestrador grava no arquivo (só vale o gravado depois de a tela pedir) e guarda a sessão. Não entra no commit.
import { existsSync, readFileSync, statSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { SENHA } from "../suporte/tela";

test("login", async ({ page }) => {
  test.setTimeout(20 * 60_000);
  const arquivo = process.env.T542_CODIGO!;
  await page.goto("/entrar");
  await page.locator("input[name=email]").fill("mariana@motorapida.com.br");
  await page.locator("input[name=senha]").fill(SENHA);
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await page.getByLabel("Dígito 1 de 6").waitFor({ timeout: 60_000 });
  const inicio = Date.now();
  console.log("PRONTO PARA O CODIGO", new Date(inicio).toLocaleTimeString("pt-BR"));
  let codigo = "";
  while (!/^\d{6}$/.test(codigo)) {
    await page.waitForTimeout(1000);
    if (existsSync(arquivo) && statSync(arquivo).mtimeMs > inicio) codigo = readFileSync(arquivo, "utf8").replace(/\D/g, "");
  }
  await page.getByLabel("Dígito 1 de 6").click();
  await page.keyboard.type(codigo);
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect(page).toHaveURL(/\/inicio/, { timeout: 60_000 });
  await page.context().storageState({ path: process.env.T542_SESSAO! });
});
