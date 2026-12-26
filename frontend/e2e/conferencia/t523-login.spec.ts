// Temporário (T-523): entra uma vez com o código que o Orquestrador grava no arquivo e guarda a sessão. Não entra no commit.
import { existsSync, readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { SENHA } from "../suporte/tela";

test("login", async ({ page }) => {
  test.setTimeout(30 * 60_000);
  const arquivo = process.env.T523_CODIGO!;
  await page.goto("/entrar");
  await page.locator("input[name=email]").fill("mariana@motorapida.com.br");
  await page.locator("input[name=senha]").fill(SENHA);
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await page.getByLabel("Dígito 1 de 6").waitFor({ timeout: 60_000 });
  console.log("PRONTO PARA O CODIGO");
  let codigo = "";
  while (!/^\d{6}$/.test(codigo)) {
    await page.waitForTimeout(2000);
    if (existsSync(arquivo)) codigo = readFileSync(arquivo, "utf8").replace(/\D/g, "");
  }
  await page.getByLabel("Dígito 1 de 6").click();
  await page.keyboard.type(codigo);
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect(page).toHaveURL(/\/inicio/, { timeout: 60_000 });
  await page.context().storageState({ path: process.env.T523_SESSAO! });
});
