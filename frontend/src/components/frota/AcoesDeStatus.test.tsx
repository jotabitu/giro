// T-518 · Baixa na ficha do veículo (o colocar à venda e o voltar para a frota saíram na T-543) (VEI-23, VEN-01, VEI-15, MOV-03; docs/api/veiculos.md,
// "Ações de status"; Veiculo-Desktop e Veiculo-Mobile, "Estados desta tela"). A API decide em `acoes` e recusa o resto; a tela só mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { contas, ErroApi, veiculos, type Eu, type VeiculoDetalhe } from "@/lib/api";
import { ajustarVeiculoFalso } from "@/testes/falsos/falso-frota";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/veiculos", useSearchParams: () => new URLSearchParams() }));
const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));

import { avisoDeSucesso, DarBaixa, errosDaBaixa, MaisAcoesDoCelular, type EstadoInicial } from "./AcoesDeStatus";
import { FichaVeiculo } from "./FichaVeiculo";

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
const ordem = (h: string, trechos: string[]) => {
  let pos = -1;
  for (const t of trechos) {
    const i = h.indexOf(t, pos + 1);
    expect(i, t).toBeGreaterThan(pos);
    pos = i;
  }
};

const ADMIN = "mariana@motorapida.com.br";
const GERENTE = "rodrigo@motorapida.com.br";
const VENDEDOR = "bruna@motorapida.com.br";
const FINANCEIRO = "financeiro@motorapida.com.br";
// Do falso: SAK-1D39 disponível (moto), QYB-5H60 à venda, QXA-4B21 alugada, UEF-8L63 disponível (carro).
const DISPONIVEL = 504;
const SO_VENDA = 507; // só para venda (aluguel desativado), antes `a_venda` (T-543)
const ALUGADO = 501;

// A API falsa limita a 10 entradas por minuto por e-mail: só entra de novo quando a pessoa muda.
let quem = "";
async function entrar(email: string) {
  if (quem === email) return;
  quem = email;
  const r = await contas.entrar({ email, senha: "senhaforte123", aparelho: "desktop" });
  if (r.etapa !== "pronto") await contas.verificar2fa(r.token_pre_2fa, { codigo: "123456" });
  sessao.eu = await contas.eu();
}

const html = (no: ReactNode) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}>{no}</QueryClientProvider>);

async function ficha(id: number): Promise<{ desktop: string; celular: string }> {
  const cache = new QueryClient();
  cache.setQueryData(["veiculo", id], await veiculos.obter(id));
  cache.setQueryData(["veiculo", id, "documentos"], await veiculos.documentos(id));
  cache.setQueryData(["veiculo", id, "locacoes"], await veiculos.locacoes(id));
  cache.setQueryData(["veiculo", id, "manutencoes"], await veiculos.manutencoes(id));
  const h = renderToStaticMarkup(
    <QueryClientProvider client={cache}>
      <FichaVeiculo id={id} />
    </QueryClientProvider>,
  );
  const [, desktop = "", celular = ""] = h.replace(/^(<link[^>]*>)+/, "").match(/^<div class="hidden md:block">(.*)<\/div><div class="md:hidden">(.*)<\/div>$/s) ?? [];
  return { desktop, celular };
}

/** O cabeçalho do desktop: do título até os indicadores. */
const cabecalho = (desktop: string) => texto(desktop.slice(0, desktop.indexOf("Ocupação")));
/** O painel "Ações" da coluna lateral: Movimentar, Transferir, oficina e, por último, Dar baixa e Excluir. */
const painel = (desktop: string) => (desktop.includes(">Ações</h2>") ? texto(desktop.slice(desktop.indexOf(">Ações</h2>"), desktop.indexOf(">Dados</h2>"))) : "");

const falha = async (p: Promise<unknown>): Promise<ErroApi> => {
  try {
    await p;
  } catch (e) {
    if (e instanceof ErroApi) return e;
  }
  throw new Error("esperava ErroApi");
};

const nada = () => {};
type Dialogo = typeof DarBaixa;
const janela = (D: Dialogo, v: VeiculoDetalhe, opcoes: { celular?: boolean; inicial?: EstadoInicial } = {}) => html(<D v={v} aoFechar={nada} aoConcluir={nada} {...opcoes} />);

const desfazer: (() => void)[] = [];
const ajustar = (...args: Parameters<typeof ajustarVeiculoFalso>) => desfazer.push(ajustarVeiculoFalso(...args));
afterEach(() => {
  while (desfazer.length) desfazer.pop()?.();
});

describe("VEI-23: as ações que a API libera, por perfil e estado", () => {
  it("test_ven_01_sem_colocar_a_venda_nem_voltar_para_a_frota", async () => {
    // T-543: todo veículo é vendável (VEN-01); o "Colocar à venda" e o "Voltar para a frota" saíram da ficha.
    await entrar(GERENTE);
    for (const id of [DISPONIVEL, SO_VENDA]) {
      const { desktop, celular } = await ficha(id);
      ordem(cabecalho(desktop), ["Editar"]);
      ordem(painel(desktop), ["Movimentar", "Mandar para oficina", "Excluir"]);
      expect(texto(desktop + celular)).not.toMatch(/Colocar à venda|Voltar para a frota|Dar baixa/);
    }
  });

  it("test_mov_03_administrador_ve_dar_baixa_menos_no_alugado", async () => {
    await entrar(ADMIN);
    const disponivel = (await ficha(DISPONIVEL)).desktop;
    ordem(painel(disponivel), ["Dar baixa", "Excluir"]);
    const alugadoHtml = (await ficha(ALUGADO)).desktop;
    expect(cabecalho(alugadoHtml) + painel(alugadoHtml)).not.toMatch(/Dar baixa/);
    // Dar baixa é uma linha de perigo no painel "Ações", como o Excluir.
    expect(disponivel).toMatch(/<button type="button" class="wl-acao wl-acao--perigo"[^>]*>.*?class="wl-acao__nome">Dar baixa<\/span>/);
  });

  it("test_ven_01_vendedor_e_financeiro_nao_veem_nenhuma_acao_de_status", async () => {
    for (const email of [VENDEDOR, FINANCEIRO]) {
      await entrar(email);
      for (const id of [DISPONIVEL, SO_VENDA]) {
        const { desktop, celular } = await ficha(id);
        expect(texto(desktop + celular)).not.toMatch(/Colocar à venda|Voltar para a frota|Dar baixa/);
        expect(celular).not.toContain('aria-label="Mais ações"');
      }
    }
  });

  it("test_vei_23_celular_oficina_no_fim_da_ficha_e_mais_acoes_ligado", async () => {
    await entrar(GERENTE);
    const { celular } = await ficha(DISPONIVEL);
    ordem(texto(celular), ["Oficina", "Excluir veículo"]);
    expect(celular).toMatch(/<button type="button" class="wl-icon-btn wl-icon-btn--sm" aria-label="Mais ações" aria-haspopup="menu" aria-expanded="false"/);
  });
});

describe("VEI-23: menu Mais ações do celular", () => {
  const menu = async (id: number) => { const h = html(<MaisAcoesDoCelular v={await veiculos.obter(id)} aoEscolher={nada} abertoDeInicio />); return texto(h.slice(h.indexOf('role="menu"')).replace(/^[^>]*>/, "<i>")); };

  it("test_mov_03_menu_do_administrador_com_dar_baixa_por_ultimo_depois_do_separador", async () => {
    await entrar(ADMIN);
    expect(await menu(DISPONIVEL)).toBe("|Editar|Dar baixa|");
    const h = html(<MaisAcoesDoCelular v={await veiculos.obter(SO_VENDA)} aoEscolher={nada} abertoDeInicio />);
    ordem(h, ['role="menuitem"', "Editar", 'role="separator"', "text-critical-ink", "Dar baixa"]);
    expect(h).toContain('href="/veiculos/507/editar"');
  });

  it("test_vei_15_menu_do_gerente_sem_dar_baixa", async () => {
    await entrar(GERENTE);
    expect(await menu(SO_VENDA)).toBe("|Editar|");
    expect(html(<MaisAcoesDoCelular v={await veiculos.obter(SO_VENDA)} aoEscolher={nada} abertoDeInicio />)).not.toContain("separator");
  });

  it("test_ven_01_sem_acao_nenhuma_o_botao_mais_acoes_nao_aparece", async () => {
    await entrar(VENDEDOR);
    expect(html(<MaisAcoesDoCelular v={await veiculos.obter(DISPONIVEL)} aoEscolher={nada} />)).toBe("");
  });
});

describe("MOV-03: Dar baixa", () => {
  it("test_mov_03_dialogo_da_baixa_com_aviso_motivos_e_descricao", async () => {
    await entrar(ADMIN);
    const v = await veiculos.obter(DISPONIVEL);
    const h = janela(DarBaixa, v);
    ordem(texto(h), [
      "Dar baixa na SAK-1D39?",
      "A baixa não se desfaz. A moto sai da frota e das listas e fica só no histórico. Uma movimentação aberta é cancelada.",
      "Motivo da baixa",
      "Perda total",
      "Roubo",
      "Sucata",
      "Outro",
      "Descrição",
      "0/200",
      "Opcional. Ex.: boletim de ocorrência 4512/2026.",
      "Cancelar",
      "Dar baixa",
    ]);
    expect(h).toContain('class="wl-note wl-note--critical" role="alert"');
    expect(h.match(/role="radio" aria-checked="false"/g)).toHaveLength(4);
    expect(h).toContain('<button type="button" class="wl-btn bg-critical text-on-critical">Dar baixa</button>');
    // No Outro, a descrição é obrigatória: a dica de "Opcional" sai.
    expect(texto(janela(DarBaixa, v, { inicial: { motivo: "outro" } }))).not.toContain("Opcional.");
    expect(janela(DarBaixa, v, { inicial: { motivo: "roubo", descricao: "Boletim de ocorrência 4512/2026." } })).toContain('role="radio" aria-checked="true"');
    expect(texto(janela(DarBaixa, v, { inicial: { motivo: "roubo", descricao: "Boletim de ocorrência 4512/2026." } }))).toContain("32/200");
  });

  it("test_mov_03_aviso_baixar_da_api_com_a_movimentacao_aberta", async () => {
    await entrar(ADMIN);
    expect((await veiculos.obter(DISPONIVEL)).acoes.aviso_baixar).toBeNull();
    ajustar(DISPONIVEL, { movimentacaoAberta: "MOV-0002" });
    const v = await veiculos.obter(DISPONIVEL);
    expect(v.acoes.aviso_baixar).toBe("A MOV-0002 será cancelada.");
    ordem(texto(janela(DarBaixa, v)), ["Uma movimentação aberta é cancelada.", "A MOV-0002 será cancelada.", "Motivo da baixa"]);
  });

  it("test_vei_23_validacao_da_baixa_motivo_outro_e_200_caracteres", async () => {
    expect(errosDaBaixa(null, "")).toEqual({ motivo: "Escolha o motivo da baixa." });
    expect(errosDaBaixa("roubo", "")).toEqual({});
    expect(errosDaBaixa("outro", "   ")).toEqual({ descricao: "Descreva o motivo da baixa." });
    expect(errosDaBaixa("outro", "Moto parada no pátio")).toEqual({});
    expect(errosDaBaixa("sucata", "a".repeat(200))).toEqual({});
    expect(errosDaBaixa("sucata", "a".repeat(201))).toEqual({ descricao: "Use até 200 caracteres." });
    await entrar(ADMIN);
    const v = await veiculos.obter(DISPONIVEL);
    const semMotivo = janela(DarBaixa, v, { inicial: { conferir: true } });
    expect(texto(semMotivo)).toContain("Escolha o motivo da baixa.");
    const outro = janela(DarBaixa, v, { inicial: { motivo: "outro", conferir: true } });
    ordem(texto(outro), ["Descrição", "0/200", "Descreva o motivo da baixa."]);
    const longa = texto(janela(DarBaixa, v, { inicial: { motivo: "outro", descricao: "b".repeat(214), conferir: true } }));
    ordem(longa, ["214/200", "Use até 200 caracteres."]);
    // A API confere o mesmo (400 em `descricao`) e a tela mostra no campo.
    const e = await falha(veiculos.baixar(DISPONIVEL, { motivo: "outro", descricao: "" }));
    expect([e.status, e.campos?.descricao]).toEqual([400, "Descreva o motivo da baixa."]);
    expect(texto(janela(DarBaixa, v, { inicial: { motivo: "outro", erro: e } }))).toContain("Descreva o motivo da baixa.");
  });

  it("test_mov_03_baixa_registrada_com_o_motivo_no_aviso", async () => {
    await entrar(ADMIN);
    ajustar(DISPONIVEL, {});
    const depois = await veiculos.baixar(DISPONIVEL, { motivo: "roubo", descricao: "Boletim 4512/2026" });
    expect(depois.status).toBe("baixado");
    expect(avisoDeSucesso("baixar", depois, "roubo")).toBe("Baixa da SAK-1D39 registrada: roubo.");
    expect(avisoDeSucesso("baixar", depois, "perda_total")).toBe("Baixa da SAK-1D39 registrada: perda total.");
    expect(avisoDeSucesso("baixar", depois, "outro")).toBe("Baixa da SAK-1D39 registrada.");
  });

  it("test_mov_03_recusas_da_api_alugado_venda_aberta_e_perfil", async () => {
    await entrar(ADMIN);
    const alugada = await falha(veiculos.baixar(ALUGADO, { motivo: "roubo", descricao: "" }));
    expect([alugada.status, alugada.codigo]).toEqual([409, "transicao_veiculo"]);
    const h = janela(DarBaixa, await veiculos.obter(ALUGADO), { inicial: { erro: alugada } });
    ordem(texto(h), ["Dar baixa na QXA-4B21?", "Esta moto está alugada. Dê baixa depois da devolução.", "Fechar"]);
    expect(texto(h)).not.toMatch(/Motivo da baixa|Cancelar/);

    ajustar(SO_VENDA, { vendaAberta: { id: 177, codigo: "VEN-0177" } });
    const venda = await falha(veiculos.baixar(SO_VENDA, { motivo: "roubo", descricao: "" }));
    const comVenda = janela(DarBaixa, await veiculos.obter(SO_VENDA), { inicial: { erro: venda } });
    ordem(texto(comVenda), ["Este veículo tem uma venda em andamento (VEN-0177).", "Encerre ou marque a venda como perdida antes de dar baixa.", "Fechar", "Ver a venda"]);

    await entrar(GERENTE);
    const proibido = await falha(veiculos.baixar(DISPONIVEL, { motivo: "roubo", descricao: "" }));
    expect(proibido.status).toBe(403);
    await entrar(ADMIN);
    expect(texto(janela(DarBaixa, await veiculos.obter(DISPONIVEL), { inicial: { motivo: "roubo", erro: proibido } }))).toContain("Seu perfil não tem acesso a esta ação.");
  });
});
