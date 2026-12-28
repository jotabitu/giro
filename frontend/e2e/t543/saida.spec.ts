// Vistoria de saída da LOC-2866 (locação com compra gerada pela VEN-0004), como Mariana. Depois a retirada vai pela API.
import { mkdirSync } from "node:fs";
import path from "node:path";
import { expect, test, type Locator, type Page } from "@playwright/test";
import { fotoDeTeste } from "../suporte/tela";
import { entrarComo } from "./sessao";

const FOTOS = ["Frente", "Traseira", "Lateral esquerda", "Lateral direita", "Painel e hodômetro"];
const ITENS = ["Pneus e freios", "Luzes e buzina", "Retrovisores", "Documento e chave", "Acessórios entregues"];
const LOC = Number(process.env.QA_LOC ?? 52);
const entrada = (page: Page, p: string): Locator => page.getByRole("button", { name: new RegExp(`^${p}:`) }).locator("xpath=following-sibling::input[1]");

test.use({ viewport: { width: 1440, height: 900 } });
test("vistoria de saída", async ({ browser }, info) => {
  test.skip(info.project.name !== "desktop");
  const context = await browser.newContext(info.project.use);
  await entrarComo(context, "mariana");
  const page = await context.newPage();
  await page.goto(`/locacoes/${LOC}/vistoria`);
  await page.waitForLoadState("networkidle");
  for (const p of FOTOS) await entrada(page, p).setInputFiles(fotoDeTeste());
  await page.getByRole("group", { name: "Nível de combustível" }).getByRole("button").last().click();
  for (const n of ITENS) await page.getByRole("checkbox", { name: n }).click();
  const km = page.getByLabel("Quilometragem na saída");
  
  await km.fill(process.env.QA_KM ?? "6500");
  await km.blur();
  const concluir = page.getByRole("button", { name: "Continuar para assinatura" });
  await expect(concluir).toBeEnabled();
  await concluir.click();
  await expect(page).toHaveURL(new RegExp(`/locacoes/${LOC}$`));
  mkdirSync("test-results/t543", { recursive: true });
  await context.close();
});
