// T-523 · A locação com intenção de compra é uma venda (VEN-29) e a chave em "Regras de negócio" (LOC-18), com a VEN-0179 de
// docs/regras/dados-de-teste.md. Etiqueta, situação, valor, textos e ações vêm da API; a tela só mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Eu, ListaDeVendas, LocacaoCompleta, Venda, VendaDetalhe } from "@/lib/api";
import { rotaPermitida } from "@/lib/menu";
import { REGRAS_LIGADAS } from "@/testes/falsos/falso-regras-negocio";
import { VENDA_DA_QUITACAO } from "@/testes/falsos/falso-vendas";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/vendas", useSearchParams: () => new URLSearchParams() }));

import { Chaves, ConfirmarDesligar } from "@/components/admin/RegrasDeNegocio";
import { NovaLocacao } from "@/components/locacoes/NovaLocacao";
import { EscolherVeiculo } from "@/components/locacoes/SeletoresDaLocacao";
import { ListaDeVendas as TelaVendas } from "./ListaDeVendas";
import { destinoDaModalidade, FormularioDaVenda } from "./TelaDaVenda";
import { DetalheDaVendaDaLocacao } from "./VendaDaLocacao";

sessao.eu = { filiais: [{ id: 1, nome: "Filial Centro" }], pode: { vendas_criar: true } };

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
function html(el: ReactElement, semear?: (c: QueryClient) => void) {
  const c = new QueryClient();
  semear?.(c);
  return renderToStaticMarkup(<QueryClientProvider client={c}>{el}</QueryClientProvider>);
}

const VEN_0179: VendaDetalhe = {
  ...VENDA_DA_QUITACAO,
  id: 179,
  codigo: "VEN-0179",
  veiculo: { id: 655, placa: "TBC5H21", modelo: "Honda Pop 110i" },
  locacao: { id: 2910, codigo: "LOC-2910" },
  comissao_centavos: null,
  transferencia: { feita_em: null, registrada_por: null, pendente: false },
  acoes: { ...VENDA_DA_QUITACAO.acoes, registrar_transferencia: false },
  calculo: null,
  aprovacao: null,
  contrato: null,
  conta_entrada: null,
  documentos: null,
  perder_texto: null,
  conclusao_texto: null,
} as VendaDetalhe;

const lista = (resultados: Venda[]): ListaDeVendas => ({ proximo: null, anterior: null, resultados });

describe("Vendas: a venda da locação com compra (VEN-29)", () => {
  const mes = new Date().toISOString().slice(0, 7);
  const normal: Venda = { ...VEN_0179, id: 173, codigo: "VEN-0173", origem: "balcao", origem_rotulo: "Balcão", tipo_contrato: "venda", tipo_contrato_rotulo: "Venda", locacao: null, comprador_nome: "Paulo Rocha", comissao_centavos: 23700 };
  const h = () =>
    html(<TelaVendas />, (c) => {
      c.setQueryData(["vendas", "pendentes", ""], lista([]));
      c.setQueryData(["vendas", "abertas", "todas", "", null], lista([]));
      c.setQueryData(["vendas", "vendidas", mes, "", null], lista([VEN_0179, normal]));
    });

  it("test_ven_29_linha_com_etiqueta_valor_forma_sem_comissao_e_ver_locacao", () => {
    const pagina = h();
    const t = texto(pagina);
    for (const esperado of ["VEN-0179 · LOC-2910", "Honda Pop 110i", "TBC-5H21", "R$ 15.900,00", "entrada + 104× semanais", "Vendida 07 out", "Locação com compra", "Ver locação", "|—|", "|Venda|"]) expect(t, esperado).toContain(esperado);
    expect(pagina).toContain('href="/locacoes/2910"');
    // O detalhe abre pelo nome do cliente.
    expect(pagina).toMatch(/href="\/vendas\/179"[^>]*>Lucas Ferreira/);
  });

  it("test_ven_29_detalhe_sem_etapas_nem_acoes", () => {
    const pagina = html(<DetalheDaVendaDaLocacao venda={VEN_0179} />);
    const t = texto(pagina);
    for (const esperado of ["VEN-0179 · Lucas Ferreira", "Vendida 07 out", "Cliente", "Veículo", "TBC-5H21", "Vendedor", "Valor", "R$ 15.900,00", "Tipo de contrato", "Locação com compra", "Locação", "LOC-2910", "Ver locação"]) expect(t, esperado).toContain(esperado);
    for (const fora of ["1 · Negócio", "Pagamento", "Marcar como perdida", "Trocar vendedor", "Preparar assinatura", "Motivo", "Detran", "<button"]) expect(pagina, fora).not.toContain(fora);
  });

  it("test_ven_29_detalhe_cancelada_com_motivo_e_quitada_com_a_transferencia", () => {
    const cancelada = texto(html(<DetalheDaVendaDaLocacao venda={{ ...VEN_0179, status: "cancelada", situacao_texto: "Cancelada · locação encerrada antes da quitação", motivo_cancelamento: "Locação LOC-2910 encerrada antes da quitação" }} />));
    expect(cancelada).toContain("Cancelada · locação encerrada antes da quitação");
    expect(cancelada).toContain("Motivo|Locação LOC-2910 encerrada antes da quitação");
    const quitada = texto(html(<DetalheDaVendaDaLocacao venda={{ ...VEN_0179, transferencia: { feita_em: null, registrada_por: null, pendente: true } }} />));
    expect(quitada).toContain("Falta a transferência no Detran");
  });
});

describe("Nova venda: Modalidade (VEN-29, LOC-18)", () => {
  const modalidades = {
    mostrar: true,
    titulo: "Modalidade",
    padrao: "venda",
    opcoes: [
      { valor: "venda", rotulo: "Venda normal", ajuda: "Proposta, assinatura e pagamento da venda.", destino: null },
      { valor: "locacao_compra", rotulo: "Locação com intenção de compra", ajuda: "O cliente paga as parcelas e fica com o veículo ao quitar. Abre a Nova locação.", destino: "/locacoes/nova?tipo=intencao_compra" },
    ],
  };

  it("test_ven_29_secao_no_topo_com_venda_normal_escolhida", () => {
    const pagina = html(<FormularioDaVenda />, (c) => c.setQueryData(["vendas-modalidades"], modalidades));
    const t = texto(pagina);
    for (const esperado of ["Modalidade", "Venda normal", "Proposta, assinatura e pagamento da venda.", "Locação com intenção de compra", "Abre a Nova locação."]) expect(t, esperado).toContain(esperado);
    expect(t.indexOf("Modalidade")).toBeLessThan(t.indexOf("Veículo e cliente"));
    expect(pagina).toMatch(/aria-checked="true"[^>]*><span[^>]*>Venda normal/);
  });

  it("test_loc_18_desligada_a_secao_some_e_a_venda_salva_nao_tem", () => {
    const desligada = texto(html(<FormularioDaVenda />, (c) => c.setQueryData(["vendas-modalidades"], { ...modalidades, mostrar: false, opcoes: [] })));
    expect(desligada).not.toContain("Modalidade");
    const salva = texto(html(<FormularioDaVenda venda={{ ...VEN_0179, tipo_contrato: "venda", locacao: null, status: "proposta" }} />, (c) => c.setQueryData(["vendas-modalidades"], modalidades)));
    expect(salva).not.toContain("Modalidade");
  });

  it("test_ven_29_o_destino_leva_so_o_cliente", () => {
    expect(destinoDaModalidade("/locacoes/nova?tipo=intencao_compra", 1310)).toBe("/locacoes/nova?tipo=intencao_compra&cliente=1310");
    expect(destinoDaModalidade("/locacoes/nova?tipo=intencao_compra", null)).toBe("/locacoes/nova?tipo=intencao_compra");
  });
});

describe("Nova locação: tipos da API (LOC-18)", () => {
  it("test_loc_18_desligada_so_a_comum", () => {
    const t = texto(
      html(<NovaLocacao />, (c) => c.setQueryData(["locacao-tipos"], { compra_ligada: false, tipos: [{ valor: "comum", rotulo: "Comum" }] })),
    );
    expect(t).toContain("Comum");
    expect(t).not.toContain("Com intenção de compra");
  });
});

describe("Nova locação: rascunho com compra de antes da chave desligada (LOC-18, CA-523-18)", () => {
  const AVISO = "A locação com intenção de compra está desligada em Configurações › Regras de negócio. Mude para Comum ou descarte este rascunho.";
  const rascunho = (compra_desligada: unknown) =>
    ({ id: 2911, codigo: "LOC-2911", status: "rascunho", tipo: "intencao_compra", tipo_rotulo: "Com intenção de compra", compra_desligada, acoes: { editar: true, confirmar: compra_desligada === null } }) as unknown as LocacaoCompleta;
  const tela = (compra_desligada: unknown, compraLigada = false) =>
    html(<NovaLocacao rascunhoInicial={2911} />, (c) => {
      c.setQueryData(["locacao-tipos"], { compra_ligada: compraLigada, tipos: [{ valor: "comum", rotulo: "Comum" }, ...(compraLigada ? [{ valor: "intencao_compra", rotulo: "Com intenção de compra" }] : [])] });
      c.setQueryData(["locacao", 2911], rascunho(compra_desligada));
    });
  const TRAVADO = 'disabled=""';
  const botao = (h: string, nome: string) => h.match(new RegExp(`<button[^>]*>(?:(?!</button>).)*${nome}`))?.[0] ?? "";

  it("test_loc_18_rascunho_abre_com_o_tipo_travado_e_o_aviso_da_api", () => {
    const h = tela({ aviso: AVISO, mudar_para: { valor: "comum", rotulo: "Comum" } });
    expect(texto(h)).toContain(AVISO);
    const compra = botao(h, "Com intenção de compra");
    expect(compra).toContain('aria-pressed="true"');
    expect(compra).toContain(TRAVADO);
    const comum = botao(h, "Comum");
    expect(comum).toContain('aria-pressed="false"');
    expect(comum).not.toContain(TRAVADO);
    expect(botao(h, "Continuar para vistoria")).toContain(TRAVADO);
    expect(botao(h, "Salvar como reserva")).toContain(TRAVADO);
  });

  it("test_loc_18_rascunho_sem_mudar_para_so_o_tipo_travado", () => {
    const h = tela({ aviso: AVISO, mudar_para: null });
    expect(texto(h)).toContain(AVISO);
    expect(botao(h, "Comum")).toBe("");
  });

  it("test_loc_18_ligada_de_novo_o_rascunho_volta_como_estava", () => {
    const h = tela(null, true);
    expect(texto(h)).not.toContain(AVISO);
    expect(botao(h, "Com intenção de compra")).not.toContain(TRAVADO);
    expect(botao(h, "Comum")).not.toContain(TRAVADO);
  });
});

describe("Nova locação: veículos pelo tipo escolhido (LOC-18)", () => {
  const veiculo = (id: number, placa: string) => ({ id, marca: "Honda", modelo: "Pop 110i", placa, km_atual: 6420 });
  const semear = (c: QueryClient) => {
    c.setQueryData(["veiculos", "escolher", "disponivel", "intencao_compra", ""], { resultados: [veiculo(1, "TBC5H21")] });
    c.setQueryData(["veiculos", "escolher", "disponivel", "comum", ""], { resultados: [veiculo(2, "PVF2B18")] });
  };

  it("test_loc_18_cada_tipo_tem_a_sua_lista_de_veiculos", () => {
    const compra = texto(html(<EscolherVeiculo paraLocacao="intencao_compra" aoEscolher={() => {}} aoFechar={() => {}} />, semear));
    expect(compra).toContain("TBC-5H21");
    expect(compra).not.toContain("PVF-2B18");
    const comum = texto(html(<EscolherVeiculo paraLocacao="comum" aoEscolher={() => {}} aoFechar={() => {}} />, semear));
    expect(comum).toContain("PVF-2B18");
    expect(comum).not.toContain("TBC-5H21");
  });
});

describe("Regras de negócio (LOC-18)", () => {
  const regra = REGRAS_LIGADAS.regras[0]!;

  it("test_loc_18_chave_ligada_com_a_explicacao", () => {
    const pagina = html(<Chaves regras={REGRAS_LIGADAS} />);
    expect(texto(pagina)).toContain("Locação com intenção de compra");
    expect(texto(pagina)).toContain("Cada locação desse tipo também aparece em Vendas.");
    expect(pagina).toMatch(/role="switch"[^>]*aria-checked="true"/);
    expect(pagina).not.toContain("disabled");
  });

  it("test_loc_18_confirmacao_ao_desligar_com_os_textos_da_api", () => {
    const t = texto(html(<ConfirmarDesligar regra={regra} ocupado={false} aoConfirmar={() => {}} aoFechar={() => {}} />));
    for (const esperado of [regra.desligar.titulo, regra.desligar.texto, "Desligar", "Continuar ligada"]) expect(t, esperado).toContain(esperado);
  });

  it("test_loc_18_suporte_ve_a_chave_travada_com_o_aviso", () => {
    const aviso = "No modo suporte você não muda as regras de negócio da empresa.";
    const pagina = html(<Chaves regras={{ ...REGRAS_LIGADAS, pode_mudar: false, aviso }} />);
    expect(texto(pagina)).toContain(aviso);
    expect(pagina).toMatch(/role="switch"[^>]*disabled/);
  });

  it("test_loc_18_a_rota_e_so_do_administrador", () => {
    const eu = (administracao: boolean) => ({ pode: { administracao }, navegacao: { inicio: { rota: "/inicio" }, menu_completo: [], menu_inicio: [] } }) as unknown as Eu;
    expect(rotaPermitida(eu(true), "/admin/regras-de-negocio")).toBe(true);
    expect(rotaPermitida(eu(false), "/admin/regras-de-negocio")).toBe(false);
  });
});
