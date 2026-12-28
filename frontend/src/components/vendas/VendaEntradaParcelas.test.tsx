// T-544 · Entrada + parcelas da venda normal com as condições da VEN-30 (VEN-03, VEN-04, VEN-30), com a VEN-0177 e a VEN-0179 de
// docs/regras/dados-de-teste.md. Parcela, financiado, juros, total a prazo, lucro e margem vêm da API; a tela só mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Eu, VendaDetalhe } from "@/lib/api";
import { PARCELAMENTO_VAZIO, comoCompra, parcelamentoConfirmado, parcelamentoDaVenda, parcelamentoParaCorpo, type ParcelamentoSimulado } from "@/lib/compra-da-venda";
import { linhasDoParcelamento } from "@/lib/vendas";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/vendas", useSearchParams: () => new URLSearchParams("") }));

import { formularioDaVenda, FormularioDaVenda, propostaDoFormulario } from "./TelaDaVenda";

sessao.eu = { filiais: [{ id: 1, nome: "Filial Centro" }], pode: { vendas_criar: true } };

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
function html(el: ReactElement) {
  const c = new QueryClient();
  c.setQueryData(["vendas-modalidades"], { mostrar: false, titulo: "Modalidade", padrao: "venda", opcoes: [] });
  return renderToStaticMarkup(<QueryClientProvider client={c}>{el}</QueryClientProvider>);
}

const NENHUMA = { editar: false, enviar: false, registrar_resposta: false, pedir_aprovacao: false, perder: false, cancelar: false, registrar_transferencia: false, preparar_assinatura: false, cancelar_assinatura: false, copiar_link_contrato: false, reenviar_contrato: false, gerar_locacao: false, mudar_modalidade: false, assumir: { permitido: false, motivo: null }, apagar_dados_interessado: { permitido: false, motivo: null, janela: null }, trocar_vendedor: { permitido: false, motivo: null, janela: null } };

/** VEN-0177, 52 semanais a 1,00% com entrada de R$ 5.000,00 (CA-544-07). */
const SEMANAL: ParcelamentoSimulado = {
  periodicidade: "semanal",
  parcelas: 52,
  modo: "calcular",
  entrada_centavos: 500000,
  financiado_centavos: 1606800,
  juros_mes_pct: "1.00",
  juros_ano_pct: "12.68",
  meses_do_prazo: "12.00",
  taxa_periodo_pct: "0.23",
  parcela_centavos: 32819,
  ultima_parcela_centavos: 32819,
  total_a_prazo_centavos: 2206588,
  juros_no_prazo_centavos: 99788,
  primeiro_vencimento_texto: "7 dias depois da conclusão da venda",
  nas_periodicidades: [
    { periodicidade: "diaria", parcelas: 365, parcela_centavos: 4671 },
    { periodicidade: "semanal", parcelas: 52, parcela_centavos: 32819 },
    { periodicidade: "quinzenal", parcelas: 26, parcela_centavos: 65714 },
    { periodicidade: "mensal", parcelas: 12, parcela_centavos: 142762 },
  ],
  pede_confirmacao_juros: false,
  confirmacao_juros_texto: null,
  aviso_juros: null,
};

const VEN_0177 = {
  id: 177,
  codigo: "VEN-0177",
  status: "proposta",
  origem: "balcao",
  origem_rotulo: "Balcão",
  tipo_contrato: "venda",
  tipo_contrato_rotulo: "Venda",
  preco_tabela_travado: true,
  preco_tabela_digitado_por: null,
  modalidade: "venda",
  condicoes_compra: null,
  parcelamento: { periodicidade: "semanal", parcelas: 52, entrada_centavos: 500000, modo: "calcular", juros_mes_pct: "1.00", parcela_centavos: 32819, juros_confirmados: null },
  motivo_cancelamento: null,
  descricao: "",
  cliente: { id: 1312, nome: "Diego Martins" },
  interessado: null,
  comprador_nome: "Diego Martins",
  comprador_celular: "85983332211",
  veiculo: { id: 702, placa: "RTA2C55", modelo: "Honda CB 300F" },
  filial: { id: 1, nome: "Filial Centro" },
  vendedor: { id: 3, nome: "Bruna Alves" },
  locacao: null,
  valor: 2106800,
  preco_final_centavos: 2106800,
  forma: "entrada_parcelas",
  forma_texto: "entrada + 52× semanais de R$ 328,19",
  situacao_texto: "Proposta enviada",
  motivo_perda: null,
  proposta_enviada_em: "2026-10-07T13:00:00Z",
  proposta_vence_em: "2026-10-14",
  ultimo_contato_em: "2026-10-07T13:00:00Z",
  perdida_em: null,
  vendida_em: null,
  comissao_centavos: null,
  transferencia: { feita_em: null, registrada_por: null, pendente: false },
  contrato_pdf_disponivel: false,
  origem_site: null,
  nome_no_site: null,
  acoes: { ...NENHUMA, editar: true, enviar: true, registrar_resposta: true, perder: true },
  documentos: null,
  perder_texto: null,
  conclusao_texto: null,
  envio_texto: null,
  condicoes_texto: null,
  preco_tabela_digitado_texto: null,
  calculo: {
    preco_tabela_centavos: 2290000,
    desconto_pct: "8.00",
    desconto_centavos: 183200,
    preco_final_centavos: 2106800,
    forma: "entrada_parcelas",
    entrada_centavos: 500000,
    saldo_centavos: 1606800,
    num_parcelas: 52,
    juros_pct: "1.00",
    parcela_centavos: 32819,
    ultima_parcela_centavos: 32819,
    total_parcelas_centavos: 1706588,
    parcelamento: SEMANAL,
    comissao_centavos: 63204,
    comissao_pct: "3.00",
    precisa_aprovacao: false,
    limite_desconto_pct: "5.00",
  },
  aprovacao: null,
  contrato: null,
  conta_entrada: null,
} as unknown as VendaDetalhe;

describe("Venda normal: entrada + parcelas com as condições da VEN-30 (VEN-04, T-544)", () => {
  it("test_ven_04_campos_da_entrada_parcelas_sem_adicional_e_sem_caucao", () => {
    const t = texto(html(<FormularioDaVenda venda={VEN_0177} />));
    for (const esperado of ["Pagamento", "Entrada + parcelas", "52 parcelas semanais = 12 meses", "Diária", "Semanal", "Quinzenal", "Mensal", "Periodicidade", "Número de parcelas", "Entrada", "Juros ao mês", "Modo da parcela", "Calcular", "Digitar", "Parcela"])
      expect(t).toContain(esperado);
    expect(t).not.toContain("Adicional por parcela");
    expect(t).not.toContain("Caução");
    expect(t).not.toContain("Parcela da moto");
  });

  it("test_ven_04_resumo_mostra_o_que_a_api_calculou", () => {
    const t = texto(html(<FormularioDaVenda venda={VEN_0177} />));
    for (const esperado of ["R$ 21.068,00", "R$ 5.000,00", "R$ 16.068,00", "52× semanais de R$ 328,19", "1,00% ao mês (12,68% ao ano)", "R$ 22.065,88", "R$ 997,88", "Comissão"]) expect(t).toContain(esperado);
    expect(t).not.toContain("Lucro");
    expect(t).not.toContain("Última parcela");
  });

  it("test_ven_04_parcela_nas_quatro_periodicidades_vem_da_api", () => {
    const t = texto(html(<FormularioDaVenda venda={VEN_0177} />));
    for (const esperado of ["mesmo prazo de 12 meses", "juros 1,00% ao mês", "365 × R$ 46,71", "52 × R$ 328,19", "26 × R$ 657,14", "12 × R$ 1.427,62"]) expect(t).toContain(esperado);
  });

  it("test_ven_04_sem_juros_a_diferenca_vai_na_ultima_parcela", () => {
    const diarias: ParcelamentoSimulado = { ...SEMANAL, periodicidade: "diaria", parcelas: 365, juros_mes_pct: "0.00", juros_ano_pct: "0.00", parcela_centavos: 4402, ultima_parcela_centavos: 4472, total_a_prazo_centavos: 2106800, juros_no_prazo_centavos: 0 };
    const linhas = Object.fromEntries(linhasDoParcelamento(diarias).map((l) => [l.rotulo, l.valor]));
    expect(linhas["Parcelas"]).toBe("365× diárias de R$ 44,02");
    expect(linhas["Última parcela"]).toBe("R$ 44,72");
    expect(linhas["Juros"]).toBe("0,00% ao mês (0,00% ao ano)");
    expect(linhas["Juros no prazo"]).toBe("R$ 0,00");
  });

  it("test_ven_04_sem_entrada_nao_mostra_a_linha_da_entrada", () => {
    const semEntrada: ParcelamentoSimulado = { ...SEMANAL, entrada_centavos: 0, financiado_centavos: 2106800, parcela_centavos: 45000, ultima_parcela_centavos: 45000, juros_mes_pct: "1.76", juros_ano_pct: "23.29", total_a_prazo_centavos: 2340000, juros_no_prazo_centavos: 233200 };
    const rotulos = linhasDoParcelamento(semEntrada).map((l) => l.rotulo);
    expect(rotulos).not.toContain("Entrada");
    expect(linhasDoParcelamento(semEntrada).find((l) => l.rotulo === "Parcelas")?.valor).toBe("52× semanais de R$ 450,00");
  });

  it("test_ven_04_juros_acima_de_1_pedem_a_confirmacao_com_o_texto_da_api", () => {
    const juros: ParcelamentoSimulado = { ...SEMANAL, entrada_centavos: 0, juros_mes_pct: "1.76", pede_confirmacao_juros: true, confirmacao_juros_texto: "Entendo e confirmo os juros de 1,76% ao mês", aviso_juros: "Locadora não é financeira: juros acima de 1% ao mês (12% ao ano) pedem confirmação. Valide o contrato com seu advogado." };
    const venda = { ...VEN_0177, calculo: { ...VEN_0177.calculo, parcelamento: juros } } as VendaDetalhe;
    const t = texto(html(<FormularioDaVenda venda={venda} />));
    expect(t).toContain("Locadora não é financeira: juros acima de 1% ao mês (12% ao ano) pedem confirmação. Valide o contrato com seu advogado.");
    expect(t).toContain("Entendo e confirmo os juros de 1,76% ao mês");
    expect(texto(html(<FormularioDaVenda venda={VEN_0177} />))).not.toContain("Entendo e confirmo");
  });

  it("test_ven_04_lucro_e_margem_so_quando_a_api_manda_e_o_alerta_vem_dela", () => {
    const comCusto: ParcelamentoSimulado = { ...SEMANAL, pago_na_moto_centavos: 1380000, lucro_centavos: 396896, margem_sobre_pago_pct: "28.76", sem_custo_compra: false, venda_abaixo_do_pago: true, alerta: "Preço final abaixo do que foi pago: o lucro vem só dos juros." };
    const venda = { ...VEN_0177, calculo: { ...VEN_0177.calculo, parcelamento: comCusto } } as VendaDetalhe;
    const t = texto(html(<FormularioDaVenda venda={venda} />));
    expect(t).toContain("Lucro · 28,8% sobre o pago");
    expect(t).toContain("R$ 3.968,96");
    expect(t).toContain("Preço final abaixo do que foi pago: o lucro vem só dos juros.");
    expect(texto(html(<FormularioDaVenda venda={VEN_0177} />))).not.toContain("Lucro");
  });

  it("test_ven_04_corpo_leva_o_parcelamento_com_as_chaves_da_api", () => {
    const f = formularioDaVenda(VEN_0177);
    expect(f.parcelamento).toMatchObject({ periodicidade: "semanal", parcelas: "52", entrada: "R$ 5.000,00", juros: "1,00%", modo: "calcular" });
    expect(propostaDoFormulario(f)).toEqual({ forma: "entrada_parcelas", desconto_pct: "8.00", parcelamento: { periodicidade: "semanal", modo: "calcular", parcelas: 52, entrada_centavos: 500000, juros_mes_pct: "1.00" } });
    // Modo Digitar: a parcela digitada vai no lugar dos juros (a API acha os juros).
    expect(parcelamentoParaCorpo({ ...f.parcelamento, entrada: "", modo: "digitar", parcelaMoto: "R$ 450,00" })).toEqual({ periodicidade: "semanal", modo: "digitar", parcelas: 52, entrada_centavos: 0, parcela_centavos: 45000 });
    // Vazio: os juros vão em 0,00 e a entrada em 0; o prazo fica por conta da API (400 em `parcelamento.parcelas`).
    expect(parcelamentoParaCorpo(PARCELAMENTO_VAZIO)).toEqual({ periodicidade: "mensal", modo: "calcular", entrada_centavos: 0, juros_mes_pct: "0.00" });
  });

  it("test_ven_04_nova_venda_comeca_vazia_com_juros_em_zero_e_mudar_a_forma_limpa", () => {
    const nova = formularioDaVenda();
    expect(nova.parcelamento).toEqual(PARCELAMENTO_VAZIO);
    expect(PARCELAMENTO_VAZIO.juros).toBe("0,00%");
    expect(parcelamentoDaVenda(undefined)).toEqual(PARCELAMENTO_VAZIO);
    // À vista: a venda não leva parcelamento.
    expect(propostaDoFormulario({ ...nova, forma: "a_vista" })).toEqual({ forma: "a_vista", desconto_pct: "0" });
    expect(formularioDaVenda({ ...VEN_0177, forma: "a_vista", calculo: { ...VEN_0177.calculo!, forma: "a_vista" }, parcelamento: null } as VendaDetalhe).parcelamento).toEqual(PARCELAMENTO_VAZIO);
  });

  it("test_ven_04_confirmacao_gravada_vem_marcada", () => {
    const confirmada = { ...VEN_0177, parcelamento: { ...(VEN_0177.parcelamento as object), juros_confirmados: { juros_mes_pct: "1.76" } } } as VendaDetalhe;
    expect(parcelamentoConfirmado(confirmada)).toBe(true);
    expect(formularioDaVenda(confirmada).confirmaJuros).toBe(true);
    expect(parcelamentoConfirmado(VEN_0177)).toBe(false);
  });

  it("test_ven_04_comoCompra_leva_o_total_a_prazo_e_zera_adicional_e_caucao", () => {
    const c = comoCompra(SEMANAL);
    expect(c).toMatchObject({ parcela_moto_centavos: 32819, parcela_cliente_centavos: 32819, recebe_pela_moto_centavos: 2206588, adicional_centavos: 0, caucao_centavos: 0 });
  });

  it("test_ven_04_venda_de_antes_continua_mensal_em_modo_calcular", () => {
    const antes = { ...VEN_0177, parcelamento: { periodicidade: "mensal", parcelas: 12, entrada_centavos: 500000, modo: "calcular", juros_mes_pct: "0.00", parcela_centavos: 133900, juros_confirmados: null }, forma_texto: "entrada + 12× mensais de R$ 1.339,00" } as unknown as VendaDetalhe;
    expect(formularioDaVenda(antes).parcelamento).toMatchObject({ periodicidade: "mensal", parcelas: "12", entrada: "R$ 5.000,00", juros: "0,00%", modo: "calcular" });
  });
});
