// @vitest-environment jsdom
// T-542, IMP-11: editar qualquer campo de qualquer linha no passo Conferir, sem recarregar a tela ao digitar.
// Critérios: CA-542-09, CA-542-09a e CA-542-09b (docs/qa/criterios/T-542.md). A conferência de verdade é da API; aqui se confere o que a tela faz com o foco e com os pedidos.
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { importacao, type Importacao } from "@/lib/api";
import { atualDoTipo } from "@/lib/importacao";
import { reiniciarImportacaoFalso } from "@/testes/falsos/falso-importacao";
import { salvamento } from "./CampoDaLinha";
import { ConferenciaDeLinhas } from "./ConferenciaDeLinhas";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
// DOM de verdade e esperas reais: com a máquina carregada 5 s não bastam.
vi.setConfig({ testTimeout: 30_000 });
// O jsdom não traz o <dialog> modal: um polyfill mínimo basta para ver o diálogo abrir e fechar.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const planilha = (nome: string) => new File(["x"], nome);

/** Como a tela própria: a importação vem da lista (que recarrega depois de cada correção) e a conferência recebe `imp`. */
function Host({ tipo }: { tipo: "veiculos" | "clientes" }) {
  const lista = useQuery({ queryKey: ["importacao", "lista", tipo], queryFn: () => importacao.listar(tipo) });
  const imp: Importacao | null = atualDoTipo(lista.data ?? [], tipo);
  return imp ? <ConferenciaDeLinhas imp={imp} podeCorrigir /> : <p>Carregando</p>;
}

let raiz: Root;
let cliente: QueryClient;
let recipiente: HTMLDivElement;

async function esperar(condicao: () => boolean, rotulo: string) {
  for (let i = 0; i < 100; i++) {
    if (condicao()) return;
    await act(async () => {
      await new Promise((r) => setTimeout(r, 25));
    });
  }
  throw new Error(`Não apareceu: ${rotulo}`);
}

async function abrir(tipo: "veiculos" | "clientes", arquivo: string) {
  await importacao.enviar({ tipo, arquivo: planilha(arquivo) });
  cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  recipiente = document.createElement("div");
  document.body.appendChild(recipiente);
  raiz = createRoot(recipiente);
  await act(async () => {
    raiz.render(
      <QueryClientProvider client={cliente}>
        <Host tipo={tipo} />
      </QueryClientProvider>,
    );
  });
  await esperar(() => Boolean(recipiente.querySelector('input[aria-label="Corrigir placa da linha 6"]')) || Boolean(recipiente.querySelector('input[aria-label^="Corrigir"]')), "campos da conferência");
}

const campo = (rotulo: string) => recipiente.querySelector<HTMLInputElement>(`input[aria-label="${rotulo}"]`);
const texto = () => recipiente.textContent ?? "";

/** Digita como a pessoa: um caractere por vez, com o evento de input do React. */
async function digitar(el: HTMLInputElement, valor: string) {
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(el, valor);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

async function sair(el: HTMLInputElement) {
  await act(async () => {
    el.blur();
  });
}

// Os testes de foco e de "sair da célula" não podem esbarrar no salvamento automático; os do salvamento encurtam o prazo.
beforeEach(() => {
  reiniciarImportacaoFalso();
  salvamento.atrasoMs = 60_000;
});
afterEach(async () => {
  await act(async () => raiz.unmount());
  recipiente.remove();
  vi.restoreAllMocks();
});

describe("Conferir editável (IMP-11)", () => {
  it("CA-542-09b: digitar não recarrega: o campo é o mesmo, o foco e o cursor ficam, e nada vai à API até sair da célula", async () => {
    const corrigir = vi.spyOn(importacao, "corrigir");
    const linhas = vi.spyOn(importacao, "linhas");
    await abrir("veiculos", "lote-honda-dezembro.csv");
    const entrada = campo("Corrigir placa da linha 6")!;
    expect(entrada).not.toBeNull();
    entrada.focus();
    const consultasAntes = linhas.mock.calls.length;

    for (const parcial of ["T", "TB", "TBF", "TBF1", "TBF1C", "TBF1C1"]) {
      await digitar(entrada, parcial);
      // Chega uma atualização de fora no meio da digitação (contagens e lista recarregando): nada disso pode tirar a pessoa do campo.
      await act(async () => {
        await cliente.invalidateQueries({ queryKey: ["importacao", "lista"] });
      });
      expect(campo("Corrigir placa da linha 6"), "o campo foi trocado por outro (a tabela recarregou)").toBe(entrada);
      expect(document.activeElement).toBe(entrada);
      expect(entrada.value).toBe(parcial);
      expect(entrada.selectionStart).toBe(parcial.length);
      expect(texto()).not.toContain("Carregando as linhas");
    }
    expect(corrigir).not.toHaveBeenCalled();
    expect(linhas.mock.calls.length).toBe(consultasAntes);

    // Enter envia; sair do campo depois não envia de novo (o valor já foi).
    await digitar(entrada, "TBF1C11");
    await act(async () => {
      entrada.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    });
    await esperar(() => corrigir.mock.calls.length === 1, "pedido de correção");
    expect(corrigir.mock.calls[0]!.slice(1, 3)).toEqual([6, { placa: "TBF1C11" }]);
    expect(document.activeElement).toBe(entrada);
    await sair(entrada);
    await act(async () => {
      await new Promise((r) => setTimeout(r, 100));
    });
    expect(corrigir).toHaveBeenCalledTimes(1);
  });

  it("CA-542-09: ao sair da célula só aquela linha e as contagens mudam; a linha corrigida fica no lugar até trocar de filtro", async () => {
    await abrir("veiculos", "lote-honda-dezembro.csv");
    expect(texto()).toContain("Prontas · 22");
    expect(texto()).toContain("Com erro · 2");
    const linhas = recipiente.querySelectorAll("tbody tr").length;
    const entrada = campo("Corrigir placa da linha 6")!;
    entrada.focus();
    await digitar(entrada, "TBF1C11");
    await sair(entrada);
    await esperar(() => texto().includes("Prontas · 23"), "contagens novas");
    expect(texto()).toContain("Com erro · 1");
    // Filtro "Com erro" continua aberto, com a mesma tabela e a linha 6 ainda nela (agora pronta).
    expect(recipiente.querySelector('button[aria-pressed="true"]')?.textContent).toContain("Com erro");
    expect(recipiente.querySelectorAll("tbody tr").length).toBe(linhas);
    expect(campo("Corrigir placa da linha 6")).toBe(entrada);
    expect(entrada.value).toBe("TBF1C11");
    expect(texto()).not.toContain("Carregando as linhas");
    // Trocar de filtro é que tira a linha da lista de erros: vai para "Prontas" e volta para "Com erro".
    const chip = (inicio: string) => [...recipiente.querySelectorAll("button")].find((b) => b.textContent?.startsWith(inicio))!;
    await act(async () => chip("Prontas").click());
    await act(async () => chip("Com erro").click());
    await esperar(() => recipiente.querySelectorAll("tbody tr").length === 1, "só a linha 19 no filtro Com erro");
    expect(campo("Corrigir placa da linha 19")).not.toBeNull();
  });

  it("CA-542-09: placa já da frota continua com erro e mostra a mensagem da API", async () => {
    await abrir("veiculos", "lote-honda-dezembro.csv");
    const entrada = campo("Corrigir placa da linha 6")!;
    entrada.focus();
    await digitar(entrada, "QXA4B21");
    await sair(entrada);
    await esperar(() => /já|cadastrad|frota/i.test(recipiente.querySelector("tbody tr")?.textContent ?? ""), "mensagem de placa já cadastrada");
    expect(texto()).toContain("Com erro · 2");
  });

  it("CA-542-09a: qualquer campo de qualquer linha: a linha pronta abre todos os campos; apagar o modelo vira erro", async () => {
    const corrigir = vi.spyOn(importacao, "corrigir");
    await abrir("veiculos", "lote-honda-dezembro.csv");
    await act(async () => {
      [...recipiente.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Todas"))!.click();
    });
    await esperar(() => Boolean(recipiente.querySelector('button[aria-label="Editar todos os campos da linha 2"]')), "botão Editar da linha 2");
    await act(async () => {
      recipiente.querySelector<HTMLButtonElement>('button[aria-label="Editar todos os campos da linha 2"]')!.click();
    });
    const cor = campo("Cor da linha 2")!;
    expect(cor).not.toBeNull();
    cor.focus();
    await digitar(cor, "Branca");
    await sair(cor);
    await esperar(() => corrigir.mock.calls.length === 1, "pedido da cor");
    expect(corrigir.mock.calls[0]!.slice(1, 3)).toEqual([2, { cor: "Branca" }]);
    await esperar(() => !cor.hasAttribute("aria-busy"), "resposta da cor");
    expect(texto()).toContain("Prontas · 22");

    const modelo = campo("Modelo da linha 2")!;
    modelo.focus();
    await digitar(modelo, "");
    await sair(modelo);
    await esperar(() => texto().includes("Prontas · 21"), "linha 2 com erro");
    expect(texto()).toContain("Com erro · 3");
    expect(campo("Modelo da linha 2")).toBe(modelo);
  });

  it("CA-542-09a: linha de cliente que já é cliente também se edita (e-mail)", async () => {
    const corrigir = vi.spyOn(importacao, "corrigir");
    await abrir("clientes", "clientes-indicacoes.csv");
    await act(async () => {
      [...recipiente.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Já cadastrados"))!.click();
    });
    await esperar(() => Boolean(recipiente.querySelector('button[aria-label^="Editar todos os campos da linha"]')), "botão Editar de um já cadastrado");
    const botao = recipiente.querySelector<HTMLButtonElement>('button[aria-label^="Editar todos os campos da linha"]')!;
    const numero = Number(botao.getAttribute("aria-label")!.replace(/\D/g, ""));
    await act(async () => botao.click());
    const email = campo(`E-mail da linha ${numero}`)!;
    expect(email).not.toBeNull();
    email.focus();
    await digitar(email, "novo@exemplo.com.br");
    await sair(email);
    await esperar(() => corrigir.mock.calls.length === 1, "pedido do e-mail");
    expect(corrigir.mock.calls[0]!.slice(1, 3)).toEqual([numero, { email: "novo@exemplo.com.br" }]);
  });
});

const pausa = (ms: number) =>
  act(async () => {
    await new Promise((r) => setTimeout(r, ms));
  });

describe("Salvamento automático do campo (IMP-11)", () => {
  beforeEach(() => {
    salvamento.atrasoMs = 150;
  });

  it("salva sozinho quando a pessoa para de digitar, sem perder o foco nem o cursor, e mostra Salvando… e depois Salvo", async () => {
    const corrigir = vi.spyOn(importacao, "corrigir");
    await abrir("veiculos", "lote-honda-dezembro.csv");
    const entrada = campo("Corrigir placa da linha 6")!;
    entrada.focus();
    await digitar(entrada, "TBF1C11");
    expect(texto()).toContain("Salvando…");
    expect(corrigir).not.toHaveBeenCalled();
    await esperar(() => corrigir.mock.calls.length === 1, "salvamento depois da pausa");
    expect(corrigir.mock.calls[0]!.slice(1, 3)).toEqual([6, { placa: "TBF1C11" }]);
    await esperar(() => texto().includes("Salvo") && !texto().includes("Salvando…"), "Salvo");
    await esperar(() => texto().includes("Prontas · 23"), "contagens novas");
    // Ainda com o foco no mesmo campo, com o texto e o cursor onde estavam.
    expect(campo("Corrigir placa da linha 6")).toBe(entrada);
    expect(document.activeElement).toBe(entrada);
    expect(entrada.value).toBe("TBF1C11");
    expect(entrada.selectionStart).toBe(7);
    // Sair do campo depois não manda de novo o que já foi.
    await sair(entrada);
    await pausa(250);
    expect(corrigir).toHaveBeenCalledTimes(1);
  });

  it("voltar a digitar cancela o envio marcado: só o último texto vai, uma vez", async () => {
    const corrigir = vi.spyOn(importacao, "corrigir");
    await abrir("veiculos", "lote-honda-dezembro.csv");
    salvamento.atrasoMs = 1_000;
    const entrada = campo("Corrigir placa da linha 6")!;
    entrada.focus();
    await digitar(entrada, "TBF1C1");
    await pausa(400);
    await digitar(entrada, "TBF1C11");
    await pausa(400);
    expect(corrigir).not.toHaveBeenCalled();
    await esperar(() => corrigir.mock.calls.length === 1, "envio do último texto");
    expect(corrigir.mock.calls[0]!.slice(1, 3)).toEqual([6, { placa: "TBF1C11" }]);
    await pausa(1_300);
    expect(corrigir).toHaveBeenCalledTimes(1);
  });

  it("sair do campo e o Enter salvam na hora, e o envio marcado não repete", async () => {
    salvamento.atrasoMs = 5_000;
    const corrigir = vi.spyOn(importacao, "corrigir");
    await abrir("veiculos", "lote-honda-dezembro.csv");
    const entrada = campo("Corrigir placa da linha 6")!;
    entrada.focus();
    await digitar(entrada, "TBF1C11");
    await sair(entrada);
    await esperar(() => corrigir.mock.calls.length === 1, "envio ao sair");
    entrada.focus();
    await digitar(entrada, "TBF1C12");
    await act(async () => {
      entrada.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    });
    await esperar(() => corrigir.mock.calls.length === 2, "envio no Enter");
    expect(corrigir.mock.calls[1]!.slice(1, 3)).toEqual([6, { placa: "TBF1C12" }]);
    await pausa(300);
    expect(corrigir).toHaveBeenCalledTimes(2);
  });

  it("um pedido por vez e a resposta atrasada não sobrescreve: o texto mais novo vai depois da resposta do anterior", async () => {
    const real = importacao.corrigir.bind(importacao);
    let solta: () => void = () => {};
    const primeira = new Promise<void>((r) => (solta = r));
    const corrigir = vi.spyOn(importacao, "corrigir").mockImplementation(async (...args) => {
      if (corrigir.mock.calls.length === 1) await primeira;
      return real(...args);
    });
    await abrir("veiculos", "lote-honda-dezembro.csv");
    const entrada = campo("Corrigir placa da linha 6")!;
    entrada.focus();
    await digitar(entrada, "TBF1C11");
    await esperar(() => corrigir.mock.calls.length === 1, "primeiro envio (preso)");
    await digitar(entrada, "TBF1C12");
    await pausa(400);
    // O segundo texto já passou do prazo, mas espera o primeiro pedido terminar.
    expect(corrigir).toHaveBeenCalledTimes(1);
    expect(entrada.value).toBe("TBF1C12");
    solta();
    await esperar(() => corrigir.mock.calls.length === 2, "segundo envio depois da resposta do primeiro");
    expect(corrigir.mock.calls[1]!.slice(1, 3)).toEqual([6, { placa: "TBF1C12" }]);
    await esperar(() => !entrada.hasAttribute("aria-busy"), "fim dos envios");
    expect(entrada.value).toBe("TBF1C12");
    expect(document.activeElement).toBe(entrada);
    const final = (await importacao.linhas((await importacao.listar("veiculos"))[0]!.id)).find((l) => l.numero === 6)!;
    expect(final.dados.placa).toBe("TBF1C12");
  });

  it("a cor de erro da célula só aparece ao sair do campo: não pisca no meio da digitação", async () => {
    const corrigir = vi.spyOn(importacao, "corrigir");
    await abrir("veiculos", "lote-honda-dezembro.csv");
    const entrada = campo("Corrigir placa da linha 6")!;
    expect(entrada.className).toContain("border-critical");
    entrada.focus();
    await esperar(() => !entrada.className.includes("border-critical"), "sem cor de erro enquanto está no campo");
    await digitar(entrada, "TBF1");
    await esperar(() => corrigir.mock.calls.length === 1, "salvamento do texto ainda incompleto");
    await esperar(() => !entrada.hasAttribute("aria-busy"), "resposta");
    // A API ainda diz que a placa está incompleta, mas a célula não muda de cor com a pessoa digitando nela.
    expect(entrada.className).not.toContain("border-critical");
    expect(entrada.getAttribute("aria-invalid")).toBeNull();
    await sair(entrada);
    await esperar(() => entrada.className.includes("border-critical"), "cor de erro ao sair");
    expect(entrada.getAttribute("aria-invalid")).toBe("true");
  });

  it("o texto da tela avisa do salvamento", async () => {
    await abrir("veiculos", "lote-honda-dezembro.csv");
    expect(texto()).toContain("Edite qualquer célula direto na tabela. A linha é conferida de novo quando você para de digitar.");
  });
});

describe("Campo sem coluna na tabela (IMP-11)", () => {
  it("o erro de um campo que não tem coluna (e-mail) mostra só o selo com a mensagem e o Editar, na tabela e no celular", async () => {
    await abrir("clientes", "clientes-indicacoes.csv");
    const chip = (inicio: string) => [...recipiente.querySelectorAll("button")].find((b) => b.textContent?.startsWith(inicio))!;
    await act(async () => chip("Prontas").click());
    const prontaDaLista = () => [...recipiente.querySelectorAll("tbody tr")].find((tr) => /pronto/.test(tr.querySelector("td:last-child")?.textContent ?? "") && tr.querySelector("button[aria-label^=\"Editar todos\"]"));
    await esperar(() => Boolean(prontaDaLista()), "linhas prontas");
    const botao = prontaDaLista()!.querySelector<HTMLButtonElement>("button[aria-label^=\"Editar todos\"]")!;
    const numero = Number(botao.getAttribute("aria-label")!.replace(/\D/g, ""));
    await act(async () => botao.click());
    const email = campo(`E-mail da linha ${numero}`)!;
    expect(email).not.toBeNull();
    email.focus();
    await digitar(email, "semarroba");
    await sair(email);
    const linha = () => [...recipiente.querySelectorAll("tbody tr")].find((tr) => tr.querySelector(".wl-mono")?.textContent === String(numero))!;
    await esperar(() => (linha()?.textContent ?? "").includes("e-mail inválido"), `selo com a mensagem de e-mail inválido; linha ${numero}: ${linha()?.textContent}`);
    // Fecha o painel: sobra só o selo com a mensagem e o Editar, sem campo para corrigir embaixo.
    await act(async () => recipiente.querySelector<HTMLButtonElement>(`button[aria-label="Fechar todos os campos da linha ${numero}"]`)!.click());
    const situacao = linha().querySelector("td:last-child")!;
    expect(situacao.textContent).toContain("e-mail inválido");
    expect(situacao.querySelector("input")).toBeNull();
    expect(situacao.querySelector('button[aria-label^="Editar todos os campos"]')).not.toBeNull();
    expect(campo(`Corrigir e-mail da linha ${numero}`)).toBeNull();
    // Celular: o bloco da linha mostra a mensagem e "Editar os campos", sem o campo do e-mail à mostra.
    await esperar(() => Boolean(recipiente.querySelector('section[aria-label="Para ver"]')?.textContent?.includes("e-mail inválido")), "bloco no celular");
    const bloco = recipiente.querySelector('section[aria-label="Para ver"]')!;
    expect(bloco.textContent).toContain("Editar os campos");
    expect(bloco.querySelector(`input[aria-label="Corrigir e-mail da linha ${numero}"]`)).toBeNull();
  });
});

describe("Outras linhas afetadas pela correção (IMP-11, T-542)", () => {
  it("corrigir o chassi da linha 6 para o da linha 8 deixa a 8 com 'chassi repetido na linha 6', sem recarregar a tabela nem tirar o foco; voltar desfaz", async () => {
    await abrir("veiculos", "lote-honda-dezembro.csv");
    // O bloco do celular (md:hidden) também existe no DOM e repete os rótulos: aqui só interessa a tabela.
    const campo = (rotulo: string) => recipiente.querySelector<HTMLInputElement>(`section[aria-label="Conferir"] input[aria-label="${rotulo}"]`);
    await act(async () => {
      [...recipiente.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Todas"))!.click();
    });
    await esperar(() => Boolean(campo("Corrigir chassi da linha 8")), "linha 8 na tabela");
    const linha = (n: number) => [...recipiente.querySelectorAll("tbody tr")].find((tr) => tr.querySelector("td")?.textContent === String(n))!;
    const chassiDa8 = campo("Corrigir chassi da linha 8")!;
    const chassiDa6 = campo("Corrigir chassi da linha 6")!;
    const linhas = recipiente.querySelectorAll("tbody tr").length;
    expect(linha(8).textContent).toContain("pronto");
    const valorDa8 = chassiDa8.value;

    chassiDa6.focus();
    await digitar(chassiDa6, valorDa8);
    await act(async () => {
      chassiDa6.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    });
    await esperar(() => linha(8).textContent!.includes("chassi repetido na linha 6"), "linha 8 com erro de chassi repetido");
    // Sem recarregar: mesma tabela, mesmos campos, foco e texto onde estavam.
    expect(recipiente.querySelectorAll("tbody tr").length).toBe(linhas);
    expect(campo("Corrigir chassi da linha 8")).toBe(chassiDa8);
    expect(campo("Corrigir chassi da linha 6")).toBe(chassiDa6);
    expect(document.activeElement).toBe(chassiDa6);
    expect(chassiDa6.value).toBe(valorDa8);
    expect(texto()).not.toContain("Carregando as linhas");

    // Troca o chassi da 6 por outro: a 8 deixa de repetir e volta a ficar pronta.
    await digitar(chassiDa6, "9C2KC2210PR009999");
    await act(async () => {
      chassiDa6.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    });
    await esperar(() => linha(8).textContent!.includes("pronto"), "linha 8 pronta de novo");
    expect(campo("Corrigir chassi da linha 8")).toBe(chassiDa8);
    expect(document.activeElement).toBe(chassiDa6);
  });
});

describe("Excluir a linha da importação (IMP-11, T-542)", () => {
  const botaoExcluir = (n: number) => recipiente.querySelector<HTMLButtonElement>(`section[aria-label="Conferir"] button[aria-label="Excluir a linha ${n} da importação"]`);
  const dialogo = () => document.querySelector("dialog");
  const botaoDoDialogo = (texto: string) => [...(dialogo()?.querySelectorAll("button") ?? [])].find((b) => b.textContent === texto);
  const celulaDaLinha = (n: number) => [...recipiente.querySelectorAll('section[aria-label="Conferir"] tbody tr')].find((tr) => tr.querySelector("td")?.textContent === String(n));

  it("pede confirmação curta; Voltar não manda nada; Excluir tira a linha sem refazer a tabela e as contagens acompanham", async () => {
    const ignorar = vi.spyOn(importacao, "ignorar");
    await abrir("veiculos", "lote-honda-dezembro.csv");
    await act(async () => {
      [...recipiente.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Todas"))!.click();
    });
    await esperar(() => Boolean(botaoExcluir(8)), "Excluir na linha 8");
    const linhas = recipiente.querySelectorAll('section[aria-label="Conferir"] tbody tr').length;
    const placaDa9 = campo("Corrigir placa da linha 9")!;
    expect(texto()).toContain("Prontas · 22");
    // CA-542-09c: a situação da linha lê "pronto · Editar · Excluir" e não há "Ignorar" na tela.
    expect(celulaDaLinha(8)!.querySelector("td:last-child")!.textContent).toBe("pronto·Editar·Excluir");
    expect(texto()).not.toMatch(/Ignorar/);

    await act(async () => botaoExcluir(7)!.click());
    expect(dialogo()?.textContent).toContain("Excluir a linha 7 da importação?");
    expect(dialogo()?.textContent).toContain("Ela não entra no cadastro e não volta para esta importação.");
    await act(async () => botaoDoDialogo("Voltar")!.click());
    expect(ignorar).not.toHaveBeenCalled();

    await act(async () => botaoExcluir(7)!.click());
    await act(async () => botaoDoDialogo("Excluir")!.click());
    await esperar(() => ignorar.mock.calls.length === 1, "pedido de exclusão");
    expect(ignorar.mock.calls[0]!.slice(1)).toEqual([7]);
    await esperar(() => !celulaDaLinha(7), "linha 7 fora da tabela");
    await esperar(() => texto().includes("Prontas · 21"), "contagens novas");
    expect(recipiente.querySelectorAll('section[aria-label="Conferir"] tbody tr').length).toBe(linhas - 1);
    // O resto da tabela é o mesmo: nenhum campo foi trocado e nada piscou.
    expect(campo("Corrigir placa da linha 9")).toBe(placaDa9);
    expect(texto()).not.toContain("Carregando as linhas");
  });

  it("as linhas repetidas que dependiam da tirada se atualizam: a 8 volta a ficar pronta depois de tirar a 6", async () => {
    await abrir("veiculos", "lote-honda-dezembro.csv");
    await act(async () => {
      [...recipiente.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Todas"))!.click();
    });
    const chassi = (rot: string) => recipiente.querySelector<HTMLInputElement>(`section[aria-label="Conferir"] input[aria-label="${rot}"]`);
    await esperar(() => Boolean(chassi("Corrigir chassi da linha 8")), "linhas na tabela");
    const da6 = chassi("Corrigir chassi da linha 6")!;
    da6.focus();
    await digitar(da6, chassi("Corrigir chassi da linha 8")!.value);
    await sair(da6);
    await esperar(() => (celulaDaLinha(8)?.textContent ?? "").includes("chassi repetido na linha 6"), "linha 8 repetida");
    await act(async () => botaoExcluir(6)!.click());
    await act(async () => botaoDoDialogo("Excluir")!.click());
    await esperar(() => !celulaDaLinha(6), "linha 6 fora");
    await esperar(() => (celulaDaLinha(8)?.textContent ?? "").includes("pronto"), "linha 8 pronta de novo");
  });

  it("não há botão Excluir em linha já importada", async () => {
    await abrir("veiculos", "lote-honda-dezembro.csv");
    const imp = (await importacao.listar("veiculos"))[0]!;
    await importacao.importar(imp.id);
    await act(async () => {
      await cliente.invalidateQueries({ queryKey: ["importacao"] });
    });
    await act(async () => {
      [...recipiente.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Todas"))!.click();
    });
    await esperar(() => (recipiente.querySelectorAll('section[aria-label="Conferir"] tbody tr').length ?? 0) > 5, "tabela com todas as linhas");
    await esperar(() => [...recipiente.querySelectorAll('section[aria-label="Conferir"] tbody tr')].some((tr) => /importad/i.test(tr.textContent ?? "")), "linhas importadas");
    for (const tr of recipiente.querySelectorAll('section[aria-label="Conferir"] tbody tr')) {
      if (/importad/i.test(tr.textContent ?? "")) expect(tr.querySelector('button[aria-label^="Excluir"]'), tr.textContent ?? "").toBeNull();
    }
    // As que sobraram com erro continuam podendo sair.
    expect(botaoExcluir(6)).not.toBeNull();
  });

  it("no celular o bloco da linha tem o Excluir ao lado de Editar os campos, com a mesma confirmação", async () => {
    const ignorar = vi.spyOn(importacao, "ignorar");
    await abrir("veiculos", "lote-honda-dezembro.csv");
    const celular = () => recipiente.querySelector('section[aria-label="Corrigir linhas"]');
    await esperar(() => Boolean(celular()?.querySelector('button[aria-label="Excluir a linha 6 da importação"]')), "bloco da linha 6 no celular");
    await act(async () => celular()!.querySelector<HTMLButtonElement>('button[aria-label="Excluir a linha 6 da importação"]')!.click());
    expect(dialogo()?.textContent).toContain("Excluir a linha 6 da importação?");
    await act(async () => botaoDoDialogo("Excluir")!.click());
    await esperar(() => ignorar.mock.calls.length === 1, "pedido de exclusão");
    await esperar(() => !celular()?.querySelector('button[aria-label="Excluir a linha 6 da importação"]'), "bloco da linha 6 fora do celular");
  });
});
