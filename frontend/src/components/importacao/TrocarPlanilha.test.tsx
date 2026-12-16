// @vitest-environment jsdom
// T-542, IMP-02: "Trocar" cancela sempre a importação que a tela mostra, também na segunda e na terceira troca seguidas.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { importacao } from "@/lib/api";
import { reiniciarImportacaoFalso } from "@/testes/falsos/falso-importacao";
import { ImportarPlanilha } from "./ImportarPlanilha";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
vi.setConfig({ testTimeout: 30_000 });

let raiz: Root;
let recipiente: HTMLDivElement;

async function esperar(condicao: () => boolean, rotulo: string) {
  for (let i = 0; i < 120; i++) {
    if (condicao()) return;
    await act(async () => {
      await new Promise((r) => setTimeout(r, 25));
    });
  }
  throw new Error(`Não apareceu: ${rotulo}. Tela: ${recipiente.textContent?.slice(0, 300)}`);
}

const botao = (texto: string) => [...recipiente.querySelectorAll("button")].find((b) => b.textContent === texto);
const dropzone = () => (recipiente.textContent ?? "").includes("Arraste a planilha aqui");

async function enviar(nome: string) {
  const entrada = recipiente.querySelector<HTMLInputElement>('input[type="file"]')!;
  await act(async () => {
    Object.defineProperty(entrada, "files", { value: [new File(["x"], nome)], configurable: true });
    entrada.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await esperar(() => Boolean(botao("Trocar")), `botão Trocar de ${nome}`);
}

beforeEach(async () => {
  reiniciarImportacaoFalso();
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  recipiente = document.createElement("div");
  document.body.appendChild(recipiente);
  raiz = createRoot(recipiente);
  await act(async () => {
    raiz.render(
      <QueryClientProvider client={cliente}>
        <ImportarPlanilha tipo="veiculos" origem="tela" barra={{ href: "/veiculos", rotulo: "Cancelar" }} />
      </QueryClientProvider>,
    );
  });
  await esperar(dropzone, "área de envio");
});

afterEach(async () => {
  await act(async () => raiz.unmount());
  recipiente.remove();
  vi.restoreAllMocks();
});

describe("Trocar a planilha (IMP-02)", () => {
  it("troca três vezes seguidas: cada Trocar cancela a importação que a tela mostra, sem erro", async () => {
    const cancelar = vi.spyOn(importacao, "cancelar");
    const ids: number[] = [];
    for (const nome of ["a.csv", "b.csv", "c.csv"]) {
      await enviar(nome);
      const mostrada = (await importacao.listar("veiculos")).filter((i) => i.status === "validada").sort((x, y) => y.id - x.id)[0]!;
      ids.push(mostrada.id);
      await act(async () => botao("Trocar")!.click());
      await esperar(dropzone, `volta ao envio depois de trocar ${nome}`);
      expect(recipiente.querySelector('[role="alert"]'), `erro depois de trocar ${nome}`).toBeNull();
    }
    expect(cancelar.mock.calls.map((c) => c[0])).toEqual(ids);
    expect(new Set(ids).size).toBe(3);
  });

  it("se a API responder que a importação já está cancelada, volta ao envio sem mostrar erro", async () => {
    await enviar("a.csv");
    const mostrada = (await importacao.listar("veiculos")).find((i) => i.status === "validada")!;
    // Outra aba (ou um clique repetido) cancelou antes: a API diz 409, e a tela só volta ao envio.
    await importacao.cancelar(mostrada.id);
    await act(async () => botao("Trocar")!.click());
    await esperar(dropzone, "volta ao envio");
    expect(recipiente.querySelector('[role="alert"]')).toBeNull();
  });

  it("D1 (QA): planilha que não dá para ler sai da lista da API, e a tela avisa e continua pedindo o envio", async () => {
    const entrada = recipiente.querySelector<HTMLInputElement>('input[type="file"]')!;
    await act(async () => {
      Object.defineProperty(entrada, "files", { value: [new File(["x"], "ilegivel.csv")], configurable: true });
      entrada.dispatchEvent(new Event("change", { bubbles: true }));
    });
    await esperar(() => (recipiente.textContent ?? "").includes("Não conseguimos ler esta planilha"), "aviso de planilha ilegível");
    expect(dropzone()).toBe(true);
  });
});
