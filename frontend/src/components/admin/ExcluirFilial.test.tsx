// T-537 · Excluir a filial nunca usada (FIL-07; docs/api/filiais.md; Filial-Desktop/Mobile e Filiais-Desktop/Mobile).
// A API decide: `acoes.excluir` traz a confirmação pronta só com `permitido`; a tela mostra e chama a rota.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { contas, filiais, type AcaoDeExcluirFilial, type Eu } from "@/lib/api";
import { deixarAvisoParaALista } from "@/lib/aviso-da-lista";
import { horarioDaApi, horarioDoFormulario } from "@/lib/filiais";
import { reiniciarFiliaisAdminFalso, usarFilialFalso } from "@/testes/falsos/falso-filiais-admin";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("@/lib/filial-escolhida", () => ({ useFilial: () => null }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/admin/filiais", useSearchParams: () => new URLSearchParams() }));

import { ExcluirFilial, LISTA_DE_FILIAIS, nomeConfere } from "./ExcluirFilial";
import { FormularioDaFilial } from "./FormularioDaFilial";
import { ListaFiliais } from "./ListaFiliais";

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");

async function entrar(email: string) {
  const r = await contas.entrar({ email, senha: "senhaforte123", aparelho: "desktop" });
  if (r.etapa === "configurar_2fa") await contas.configurar2fa(r.token_pre_2fa);
  if (r.etapa !== "pronto") {
    const v = await contas.verificar2fa(r.token_pre_2fa, { codigo: "123456" });
    if (v.etapa !== "pronto") throw new Error("esperava pronto");
  }
  sessao.eu = await contas.eu();
}

const MESSEJANA = {
  nome: "Filial Messejana",
  matriz: false,
  endereco: { cep: "60840280", logradouro: "Av. Frei Cirilo", numero: "3120", complemento: null, bairro: "Messejana", cidade: "Fortaleza", uf: "CE" },
  horario: horarioDaApi(horarioDoFormulario({ seg: [{ abre: "08:00", fecha: "18:00" }], ter: [], qua: [], qui: [], sex: [], sab: [], dom: [] })),
};

async function messejana(desativar = true): Promise<number> {
  const { id } = await filiais.criar(MESSEJANA);
  if (desativar) await filiais.desativar(id, "Criada por engano");
  return id;
}

function comCache(no: ReactNode, cache = new QueryClient()): string {
  return renderToStaticMarkup(<QueryClientProvider client={cache}>{no}</QueryClientProvider>);
}

async function tela(id: number): Promise<string> {
  const cache = new QueryClient();
  cache.setQueryData(["filiais-admin", "lista"], await filiais.listar());
  cache.setQueryData(["filiais-admin", "detalhe", id], await filiais.obter(id));
  cache.setQueryData(["filiais-admin", "feriados", id, 2026], await filiais.feriados(id, 2026));
  return comCache(<FormularioDaFilial id={id} />, cache);
}

async function acao(id: number): Promise<AcaoDeExcluirFilial> {
  const excluir = (await filiais.obter(id)).acoes.excluir;
  if (!excluir) throw new Error("esperava acoes.excluir");
  return excluir;
}

function janela(id: number, a: AcaoDeExcluirFilial, digitado: string): string {
  return comCache(<ExcluirFilial filialId={id} acao={a} aoRecusar={() => {}} abertoDeInicio textoDeInicio={digitado} />);
}

const BOTAO_EXCLUIR = /<button[^>]*class="wl-btn wl-btn--quiet text-critical-ink"[^>]*>Excluir filial<\/button>/;

beforeEach(async () => {
  reiniciarFiliaisAdminFalso();
  await entrar("mariana@motorapida.com.br");
});

describe("FIL-07: o botão na tela Filial", () => {
  it("test_fil_07_exclui_filial_nunca_usada: filial inativa e nunca usada tem Excluir filial junto de Reativar, com a explicação", async () => {
    const html = await tela(await messejana());
    const t = texto(html);
    expect(t).toContain("|Inativa|");
    expect(html).toMatch(BOTAO_EXCLUIR);
    expect(t.indexOf("Reativar filial")).toBeLessThan(t.indexOf("Excluir filial"));
    expect(t).toContain("Só para filial criada por engano e nunca usada");
  });

  it("test_fil_07_filial_ativa_nao_exclui: filial ativa e a matriz não têm o botão", async () => {
    for (const id of [await messejana(false), 1]) {
      const t = texto(await tela(id));
      expect(t).not.toContain("Excluir filial");
      expect(t).not.toContain("Só para filial criada por engano");
    }
  });

  it("test_fil_07_filial_usada_nao_exclui: a filial usada só tem Reativar, sem aviso de exclusão", async () => {
    const id = await messejana();
    usarFilialFalso(id, ["usuario_ligado"], 1);
    const t = texto(await tela(id));
    expect(t).toContain("Reativar filial");
    expect(t).not.toContain("Excluir filial");
    expect(t).not.toContain("Tire a filial dela");
  });

  it("test_fil_07_quem_pode_excluir: com `acoes.excluir` nulo (outros perfis e o suporte) o botão não aparece", () => {
    const html = comCache(<ExcluirFilial filialId={7} acao={{ permitido: false, motivo: "x", uso: [], explicacao: null, titulo: null, texto: null, rotulo_confirmacao: null, nome_confirmacao: null }} aoRecusar={() => {}} />);
    expect(html).toBe("");
  });
});

describe("FIL-07: a janela de confirmação", () => {
  it("título, texto, nome acima do campo e Excluir filial travado até o texto ser o nome", async () => {
    const id = await messejana();
    const a = await acao(id);
    const vazia = janela(id, a, "");
    const t = texto(vazia);
    for (const trecho of ["Excluir a Filial Messejana?", "A filial sai de todas as listas e do seletor de filial, com o horário e os feriados. O nome fica livre para uma filial nova. Não dá para desfazer.", "|Filial Messejana|", "Digite o nome da filial para confirmar", "Manter filial", "Excluir filial"]) {
      expect(t, trecho).toContain(trecho);
    }
    expect(t).not.toContain("Motivo");
    expect(t.indexOf("Manter filial")).toBeLessThan(t.lastIndexOf("Excluir filial"));
    expect(vazia).toMatch(/<button type="button" class="wl-btn wl-btn--critical" disabled="">Excluir filial<\/button>/);
    expect(janela(id, a, "Filial Mesejana")).toMatch(/class="wl-btn wl-btn--critical" disabled="">Excluir filial/);
    expect(janela(id, a, "filial messejana ")).toMatch(/<button type="button" class="wl-btn wl-btn--critical">Excluir filial<\/button>/);
  });

  it("no celular, Excluir filial fica sobre Manter filial (coluna invertida)", async () => {
    const id = await messejana();
    expect(janela(id, await acao(id), "")).toContain('class="flex w-full flex-col-reverse gap-2 md:w-auto md:flex-row"');
  });

  it("test_fil_07_nome_de_confirmacao: a tela compara como a API (pontas, maiúsculas, NFC); acento e espaço do meio contam", () => {
    expect(nomeConfere("filial messejana ", "Filial Messejana")).toBe(true);
    expect(nomeConfere("FILIAL MESSEJANA", "Filial Messejana")).toBe(true);
    expect(nomeConfere("Filial São José".normalize("NFD"), "Filial São José")).toBe(true);
    expect(nomeConfere("Filial Mesejana", "Filial Messejana")).toBe(false);
    expect(nomeConfere("Messejana", "Filial Messejana")).toBe(false);
    expect(nomeConfere("Filial Sao Jose", "Filial São José")).toBe(false);
    expect(nomeConfere("  ", "  ")).toBe(false);
  });
});

describe("FIL-07: depois de excluir, a lista", () => {
  it("test_fil_07_exclui_filial_nunca_usada: a lista mostra a mensagem da API e já vem sem a filial", async () => {
    const id = await messejana();
    const { mensagem } = await filiais.excluir(id, "filial messejana ");
    expect(mensagem).toBe("Filial Messejana excluída.");
    deixarAvisoParaALista(LISTA_DE_FILIAIS, mensagem);
    const cache = new QueryClient();
    cache.setQueryData(["filiais-admin", "lista"], await filiais.listar());
    const t = texto(comCache(<ListaFiliais />, cache));
    expect(t).toContain("Filial Messejana excluída.");
    expect(t).not.toContain("Filial Messejana|");
  });
});

describe("FIL-07: regras na API falsa", () => {
  it("nome que não confere: 400 no campo; filial ativa e usada: 409 FIL-07 com a frase", async () => {
    const id = await messejana();
    await expect(filiais.excluir(id, "Messejana")).rejects.toMatchObject({ status: 400, campos: { nome_confirmacao: "O nome não confere. Digite Filial Messejana." } });
    usarFilialFalso(id, ["veiculo", "despesa"]);
    await expect(filiais.excluir(id, "Filial Messejana")).rejects.toMatchObject({ status: 409, codigo: "FIL-07", message: "Esta filial já tem veículo e despesa. Ela fica desativada e não pode ser excluída." });
    const ativa = (await filiais.criar({ ...MESSEJANA, nome: "Filial Aldeota" })).id;
    await expect(filiais.excluir(ativa, "Filial Aldeota")).rejects.toMatchObject({ status: 409, codigo: "FIL-07", message: "Desative a filial antes de excluir." });
  });
});
