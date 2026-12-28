// T-543 · Venda com a locação com compra na negociação e preço de tabela digitado (VEN-01, VEN-29, VEN-30, LOC-16, LOC-18),
// com a VEN-0179 da TBC-5H21 e a VEN-0180 da SAK-1D39 de docs/regras/dados-de-teste.md. Números, recusas e ações vêm da API.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Eu, VendaDetalhe } from "@/lib/api";
import { condicoesDaVenda, condicoesParaCorpo, CONDICOES_VAZIAS } from "@/lib/compra-da-venda";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/vendas", useSearchParams: () => new URLSearchParams("") }));

import { EscolherVeiculo } from "@/components/locacoes/SeletoresDaLocacao";
import { formularioDaVenda, FormularioDaVenda, passoDaVenda, propostaDoFormulario, TelaDaVenda } from "./TelaDaVenda";

sessao.eu = { filiais: [{ id: 1, nome: "Filial Centro" }], pode: { vendas_criar: true } };

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
function html(el: ReactElement) {
  const c = new QueryClient();
  c.setQueryData(["vendas-modalidades"], {
    mostrar: true,
    titulo: "Modalidade",
    padrao: "venda",
    opcoes: [
      { valor: "venda", rotulo: "Venda normal", ajuda: "Proposta, assinatura e pagamento da venda." },
      { valor: "locacao_compra", rotulo: "Locação com intenção de compra", ajuda: "O cliente paga as parcelas e fica com o veículo ao quitar. A proposta leva as parcelas, e a locação sai daqui." },
    ],
  });
  return renderToStaticMarkup(<QueryClientProvider client={c}>{el}</QueryClientProvider>);
}

const NENHUMA = { editar: false, enviar: false, registrar_resposta: false, pedir_aprovacao: false, perder: false, cancelar: false, registrar_transferencia: false, preparar_assinatura: false, cancelar_assinatura: false, copiar_link_contrato: false, reenviar_contrato: false, gerar_locacao: false, mudar_modalidade: false, assumir: { permitido: false, motivo: null }, apagar_dados_interessado: { permitido: false, motivo: null, janela: null }, trocar_vendedor: { permitido: false, motivo: null, janela: null } };

const COMPRA = {
  financiado_centavos: 1490000,
  meses_do_prazo: "24.00",
  taxa_periodo_pct: "0.23",
  juros_mes_pct: "1.00",
  modo: "calcular",
  parcela_moto_centavos: 16124,
  adicional_centavos: 2977,
  parcela_cliente_centavos: 19101,
  entrada_centavos: 100000,
  caucao_centavos: 30000,
  recebe_pela_moto_centavos: 1776896,
  juros_no_prazo_centavos: 186896,
  nas_periodicidades: [
    { periodicidade: "diaria", parcelas: 730, parcela_cliente_centavos: 2719 },
    { periodicidade: "semanal", parcelas: 104, parcela_cliente_centavos: 19101 },
    { periodicidade: "quinzenal", parcelas: 52, parcela_cliente_centavos: 38239 },
    { periodicidade: "mensal", parcelas: 24, parcela_cliente_centavos: 83039 },
  ],
  pede_confirmacao_juros: false,
  confirmacao_juros_texto: null,
  pago_na_moto_centavos: 1380000,
  lucro_centavos: 396896,
  margem_sobre_pago_pct: "28.76",
  sem_custo_compra: false,
  venda_abaixo_do_pago: false,
  alerta: null,
};

const VEN_0179: VendaDetalhe = {
  id: 179,
  codigo: "VEN-0179",
  status: "proposta",
  origem: "balcao",
  origem_rotulo: "Balcão",
  tipo_contrato: "locacao_compra",
  tipo_contrato_rotulo: "Locação com compra",
  preco_tabela_travado: true,
  preco_tabela_digitado_por: null,
  modalidade: "locacao_compra",
  parcelamento: null,
  condicoes_compra: { periodicidade: "semanal", parcelas: 104, entrada_centavos: 100000, modo: "calcular", juros_mes_pct: "1.00", parcela_moto_centavos: 16124, adicional_centavos: 2977, caucao_centavos: 30000, juros_confirmados: null },
  motivo_cancelamento: null,
  descricao: "",
  cliente: { id: 1206, nome: "Lucas Ferreira" },
  interessado: null,
  comprador_nome: "Lucas Ferreira",
  comprador_celular: "85983332211",
  veiculo: { id: 655, placa: "TBC5H21", modelo: "Honda Pop 110i" },
  filial: { id: 1, nome: "Filial Centro" },
  vendedor: { id: 3, nome: "Bruna Alves" },
  locacao: null,
  valor: 1590000,
  preco_final_centavos: 1590000,
  forma: "",
  forma_texto: "entrada + 104× semanais",
  situacao_texto: "Proposta enviada",
  motivo_perda: null,
  proposta_enviada_em: "2026-10-05T12:00:00Z",
  proposta_vence_em: "2026-10-12",
  ultimo_contato_em: "2026-10-05T12:00:00Z",
  perdida_em: null,
  vendida_em: null,
  comissao_centavos: null,
  transferencia: { feita_em: null, registrada_por: null, pendente: false },
  contrato_pdf_disponivel: false,
  origem_site: null,
  nome_no_site: null,
  acoes: { ...NENHUMA, editar: true, enviar: true, registrar_resposta: true, perder: true, gerar_locacao: true, mudar_modalidade: true },
  documentos: { pode_preparar: true, pendencias: [], gravidade: "alerta", texto: null },
  perder_texto: null,
  conclusao_texto: null,
  envio_texto: null,
  condicoes_texto: "entrada + 104× semanais de R$ 191,01",
  preco_tabela_digitado_texto: null,
  preco_tabela_aumentado_por: null,
  preco_tabela_aumentado_texto: null,
  calculo: {
    preco_tabela_centavos: 1590000,
    desconto_pct: "0.00",
    desconto_centavos: 0,
    preco_final_centavos: 1590000,
    forma: "",
    entrada_centavos: null,
    saldo_centavos: 0,
    num_parcelas: null,
    juros_pct: "0.00",
    parcela_centavos: null,
    ultima_parcela_centavos: null,
    total_parcelas_centavos: 0,
    compra: COMPRA,
    comissao_centavos: 0,
    comissao_pct: "3.00",
    precisa_aprovacao: false,
    limite_desconto_pct: "5.00",
    desconto_por: "percentual",
    preco_tabela_sobe: null,
    aviso_preco_tabela: null,
  },
  aprovacao: null,
  contrato: null,
  conta_entrada: null,
} as VendaDetalhe;

describe("Venda: locação com compra na negociação (VEN-29, VEN-30)", () => {
  it("test_ven_30_condicoes_no_lugar_do_pagamento_e_resumo_da_api", () => {
    const t = texto(html(<FormularioDaVenda venda={VEN_0179} />));
    for (const esperado of ["VEN-0179 · Lucas Ferreira", "Locação com compra", "Condições da locação com compra", "Periodicidade", "Número de parcelas", "Adicional por parcela", "Caução", "Abatida só da última parcela. A sobra volta na quitação.", "R$ 15.900,00", "Financiado (preço final − entrada)", "R$ 14.900,00", "104 × R$ 191,01", "R$ 17.768,96", "R$ 1.868,96", "Lucro · 28,8% sobre o pago", "R$ 3.968,96"])
      expect(t).toContain(esperado);
    expect(t).not.toContain("Forma de pagamento");
    expect(t).not.toContain("Comissão");
  });

  it("test_ven_29_passos_negocio_documentos_locacao_e_gerar_locacao", () => {
    const t = texto(html(<FormularioDaVenda venda={VEN_0179} />));
    for (const esperado of ["1 · Negócio", "2 · Documentos", "3 · Locação", "Cria a locação com as condições da proposta, em aguardando retirada. O veículo fica reservado.", "Gerar locação"]) expect(t).toContain(esperado);
    expect(t).not.toContain("3 · Assinatura");
    expect(t).not.toContain("Preparar assinatura");
  });

  it("test_ven_29_locacao_gerada_mostra_a_locacao_e_trava_a_proposta", () => {
    const gerada = { ...VEN_0179, locacao: { id: 2910, codigo: "LOC-2910" }, situacao_texto: "Aguardando retirada · LOC-2910", acoes: NENHUMA, documentos: null } as VendaDetalhe;
    const h = html(<FormularioDaVenda venda={gerada} />);
    const t = texto(h);
    expect(t).toContain("Aguardando retirada · LOC-2910");
    expect(t).toContain("Locação LOC-2910");
    expect(t).toContain("Ver locação");
    expect(h).toContain('href="/locacoes/2910"');
    expect(t).not.toContain("Gerar locação");
    expect(passoDaVenda(gerada)).toBe(2);
  });

  it("test_ven_30_juros_acima_de_1_pede_a_confirmacao_com_o_texto_da_api", () => {
    const comJuros = { ...VEN_0179, calculo: { ...VEN_0179.calculo, compra: { ...COMPRA, juros_mes_pct: "1.46", pede_confirmacao_juros: true, confirmacao_juros_texto: "Entendo e confirmo os juros de 1,46% ao mês", aviso_juros: "Locadora não é financeira: juros acima de 1% ao mês (12% ao ano) pedem confirmação. Valide o contrato com seu advogado." } } } as VendaDetalhe;
    const t = texto(html(<FormularioDaVenda venda={comJuros} />));
    expect(t).toContain("Entendo e confirmo os juros de 1,46% ao mês");
    expect(t).toContain("Locadora não é financeira");
  });

  it("test_ven_30_alerta_de_preco_abaixo_do_pago_vem_da_api_e_o_vendedor_nao_ve_custo", () => {
    const abaixo = { ...VEN_0179, calculo: { ...VEN_0179.calculo, compra: { ...COMPRA, alerta: "Preço final abaixo do que foi pago: o lucro vem só dos juros.", venda_abaixo_do_pago: true } } } as VendaDetalhe;
    expect(texto(html(<FormularioDaVenda venda={abaixo} />))).toContain("Preço final abaixo do que foi pago: o lucro vem só dos juros.");
    const { pago_na_moto_centavos: _a, lucro_centavos: _b, margem_sobre_pago_pct: _c, sem_custo_compra: _d, venda_abaixo_do_pago: _e, alerta: _f, ...semCusto } = COMPRA;
    const t = texto(html(<FormularioDaVenda venda={{ ...VEN_0179, calculo: { ...VEN_0179.calculo, compra: semCusto } } as VendaDetalhe} />));
    expect(t).toContain("R$ 17.768,96");
    expect(t).not.toContain("Lucro");
  });

  it("test_ven_29_modalidade_na_nova_venda_escolhe_pelo_que_a_api_manda", () => {
    const t = texto(html(<FormularioDaVenda />));
    for (const esperado of ["Modalidade", "Venda normal", "Locação com intenção de compra", "A proposta leva as parcelas, e a locação sai daqui."]) expect(t).toContain(esperado);
    expect(t).toContain("Pagamento");
  });

  it("test_ven_29_venda_que_nasceu_na_retirada_segue_a_locacao", () => {
    const retirada = { ...VEN_0179, origem: "locacao_compra", status: "vendida" } as VendaDetalhe;
    const t = texto(html(<TelaDaVenda id={179} />, ));
    expect(t).toContain("Carregando a venda");
    const h = (() => {
      const c = new QueryClient();
      c.setQueryData(["venda", 179], retirada);
      return renderToStaticMarkup(<QueryClientProvider client={c}><TelaDaVenda id={179} /></QueryClientProvider>);
    })();
    expect(texto(h)).toContain("Tipo de contrato");
    expect(texto(h)).not.toContain("Condições da locação com compra");
  });
});

describe("Venda: preço de tabela digitado (VEN-01)", () => {
  const SAK_1D39 = {
    ...VEN_0179,
    id: 180,
    codigo: "VEN-0180",
    modalidade: "venda",
    tipo_contrato: "venda",
    tipo_contrato_rotulo: "Venda",
    condicoes_compra: null,
    forma: "a_vista",
    preco_tabela_travado: false,
    preco_tabela_digitado_por: { id: 3, nome: "Bruna Alves" },
    preco_tabela_digitado_texto: "Preço de tabela digitado por Bruna Alves",
    veiculo: { id: 701, placa: "SAK1D39", modelo: "Honda CG 160" },
    calculo: { ...VEN_0179.calculo, preco_tabela_centavos: 1248000, preco_final_centavos: 1248000, forma: "a_vista", compra: null },
    acoes: { ...NENHUMA, editar: true, enviar: true, perder: true },
    documentos: null,
  } as unknown as VendaDetalhe;

  it("test_ven_01_preco_digitado_abre_para_quem_edita_e_diz_quem_digitou", () => {
    const h = html(<FormularioDaVenda venda={SAK_1D39} />);
    const t = texto(h);
    expect(t).toContain("Preço de tabela digitado por Bruna Alves");
    expect(h).toMatch(/<input[^>]*value="R\$ 12\.480,00"(?![^>]*disabled)/);
    expect(formularioDaVenda(SAK_1D39).precoTabela).toBe("R$ 12.480,00");
  });

  it("test_ven_01_preco_que_veio_do_veiculo_fica_travado_sem_a_linha_digitado_por", () => {
    const travada = { ...SAK_1D39, preco_tabela_travado: true, preco_tabela_digitado_por: null, preco_tabela_digitado_texto: null } as VendaDetalhe;
    const h = html(<FormularioDaVenda venda={travada} />);
    expect(texto(h)).not.toContain("digitado por");
    expect(h).toMatch(/<input[^>]*disabled=""[^>]*value="R\$ 12\.480,00"/);
    expect(formularioDaVenda(travada).precoTabela).toBe("");
  });

  it("test_ven_01_proposta_leva_o_preco_so_quando_foi_digitado_e_a_modalidade_so_quando_muda", () => {
    const base = formularioDaVenda();
    expect(propostaDoFormulario({ ...base, forma: "a_vista" })).toEqual({ forma: "a_vista", desconto_pct: "0" });
    // Voltar da locação com compra para a venda normal: a API pede a modalidade explícita.
    expect(propostaDoFormulario({ ...base, forma: "a_vista" }, "locacao_compra")).toEqual({ forma: "a_vista", desconto_pct: "0", modalidade: "venda" });
  });
});

describe("Escolha do veículo na Nova venda (VEN-01, VEN-19)", () => {
  it("test_ven_01_veiculo_sem_valor_de_venda_traz_o_aviso_e_o_com_valor_nao", () => {
    const c = new QueryClient();
    c.setQueryData(["veiculos", "escolher", undefined, null, ""], {
      resultados: [
        { id: 701, marca: "Honda", modelo: "CG 160", placa: "SAK1D39", km_atual: 3120, valor_venda_centavos: null },
        { id: 702, marca: "Honda", modelo: "Pop 110i", placa: "PVE1A07", km_atual: 6420, valor_venda_centavos: 1590000 },
      ],
    });
    const t = texto(renderToStaticMarkup(<QueryClientProvider client={c}><EscolherVeiculo aVenda aoEscolher={() => {}} aoFechar={() => {}} /></QueryClientProvider>));
    expect(t.match(/Este veículo não tem valor de venda\. Informe o preço de tabela na proposta\./g)).toHaveLength(1);
    expect(t).toContain("SAK-1D39");
    expect(t).toContain("PVE-1A07");
  });
});

describe("Condições da compra: o que a pessoa digitou vai em centavos e percentual (VEN-30)", () => {
  it("test_ven_30_condicoes_do_formulario_para_o_corpo_da_api", () => {
    const f = { ...CONDICOES_VAZIAS, periodicidade: "semanal" as const, parcelas: "104", entrada: "R$ 1.000,00", juros: "1,00%", adicional: "R$ 29,77", caucao: "R$ 300,00" };
    expect(condicoesParaCorpo(f)).toEqual({ periodicidade: "semanal", modo: "calcular", parcelas: 104, entrada_centavos: 100000, adicional_centavos: 2977, caucao_centavos: 30000, juros_mes_pct: "1.00" });
    expect(condicoesParaCorpo({ ...f, modo: "digitar", parcelaMoto: "R$ 170,00" })).toEqual({ periodicidade: "semanal", modo: "digitar", parcelas: 104, entrada_centavos: 100000, adicional_centavos: 2977, caucao_centavos: 30000, parcela_moto_centavos: 17000 });
  });

  it("test_ven_30_condicoes_parciais_do_interessado_vao_sem_inventar_o_que_falta", () => {
    expect(condicoesParaCorpo(CONDICOES_VAZIAS)).toEqual({ periodicidade: "semanal", modo: "calcular", entrada_centavos: 0, adicional_centavos: 0, caucao_centavos: 0 });
  });

  it("test_ven_30_condicoes_gravadas_voltam_para_os_campos", () => {
    expect(condicoesDaVenda(VEN_0179)).toEqual({ periodicidade: "semanal", parcelas: "104", entrada: "R$ 1.000,00", juros: "1,00%", modo: "calcular", parcelaMoto: "", adicional: "R$ 29,77", caucao: "R$ 300,00" });
    expect(condicoesDaVenda(undefined)).toEqual(CONDICOES_VAZIAS);
  });

  it("test_ven_29_mudar_a_modalidade_manda_so_as_condicoes", () => {
    const f = { ...formularioDaVenda(VEN_0179), desconto: "8%" };
    expect(propostaDoFormulario(f)).toEqual({ modalidade: "locacao_compra", desconto_pct: "8.00", condicoes_compra: expect.objectContaining({ parcelas: 104, juros_mes_pct: "1.00" }) });
  });
});
