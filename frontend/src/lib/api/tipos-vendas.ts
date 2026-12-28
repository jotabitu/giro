// Tipos de vendas, a partir do cliente gerado do OpenAPI (docs/api/vendas.md): a venda da quitação (VEN-11) e o fluxo de
// balcão da T-502: fase 1a (estados, simular, proposta e aprovação do desconto) e 1b (assinatura, entrada e vendida).
import type { components } from "./schema";

type S = components["schemas"];

export type Venda = S["Venda"];
export type VendaDetalhe = S["VendaDetalhe"];
export type ListaDeVendas = S["ListaDeVendas"];
export type OrigemDaVenda = S["OrigemVendaEnum"];
export type StatusDaVenda = S["StatusVendaEnum"];
export type AcoesDaVenda = S["AcoesDaVenda"];
export type CalculoDaVenda = S["CalculoDaVenda"];
export type AprovacaoDaVenda = S["AprovacaoDaVenda"];
export type SimulacaoDaVenda = S["SimulacaoDaVenda"];
export type InteressadoDaVenda = S["InteressadoDaVenda"];
/** Os números da tela Vendas e as metas por vendedor (T-503, fase 1c; VEN-08, VEN-09, VEN-12). */
export type ResumoDeVendas = S["ResumoDeVendas"];
export type QuadroDeMetas = S["QuadroDeMetas"];
export type DefinirMetas = S["DefinirMetas"];
export type VendaCriada = S["VendaCriada"];
export type VendaEnviada = S["VendaEnviada"];
export type LinkDaProposta = S["LinkDaProposta"];
export type DadosApagados = S["DadosApagados"];
export type JanelaApagarDados = S["JanelaApagarDados"];
export type JanelaTrocarVendedor = S["JanelaTrocarVendedor"];
export type VendedorTrocado = S["VendedorTrocado"];
export type ContratoDaVenda = S["ContratoDaVenda"];
export type ContaEntradaDaVenda = S["ContaEntradaDaVenda"];
export type DocumentosDaVenda = S["DocumentosDaVenda"];
/** A forma que a tela oferece: o financiamento fica fora da primeira entrega (VEN-03, VEN-18). */
export type FormaDaVenda = "a_vista" | "entrada_parcelas";
export type AcaoDaNovaVenda = S["AcaoVendaEnum"];
/** `abertas` = interessado, proposta, negociação e aguardando aprovação (docs/api/vendas.md). */
export type AbaDeVendas = "abertas" | "minhas" | "aguardando" | "vendidas";

export type FiltroDeVendas = {
  origem?: OrigemDaVenda;
  transferencia_pendente?: boolean;
  aba?: AbaDeVendas;
  status?: StatusDaVenda;
  /** AAAA-MM: nas vendidas, o mês da venda; nas outras, o da criação. */
  mes?: string;
  veiculo?: number;
  /** Nome do cliente ou do interessado, marca e modelo, placa (com ou sem hífen) ou número (VEN-0177 ou 177). */
  busca?: string;
  cursor?: string;
};

/** O que a tela manda para simular, criar e editar. A conta volta pronta da API. */
export type PropostaDaVenda = {
  forma?: FormaDaVenda | "";
  desconto_pct?: string;
  /** VEN-02 (T-545): o preço final digitado, no lugar do `desconto_pct`; a tela manda só o último campo digitado. */
  preco_final_centavos?: number | null;
  /** VEN-04 (T-544): a entrada e as parcelas vêm aqui, com as chaves de `condicoes_compra`. */
  parcelamento?: ParcelamentoDaVenda | null;
  /** VEN-01 (T-543): só quando o veículo não tem valor de venda; com ele, a API recusa um valor diferente. */
  preco_tabela_centavos?: number | null;
  /** VEN-29 (T-543): `locacao_compra` troca `forma` e `parcelamento` por `condicoes_compra`. */
  modalidade?: "venda" | "locacao_compra";
  condicoes_compra?: CondicoesDaCompra | null;
  /** VEN-30: a confirmação dos juros acima de 1% ao mês; vale ao enviar, ao preparar a assinatura e ao gerar a locação. */
  confirmar_juros?: boolean;
};

/** VEN-04 (T-544): a entrada + parcelas da venda normal (sem adicional e sem caução). */
export type ParcelamentoDaVenda = S["ParcelamentoEntrada"];

/** VEN-30 (T-543): o corpo das condições da locação com compra. */
export type CondicoesDaCompra = S["CondicoesCompraEntrada"];
/** `POST /api/vendas/{id}/locacao/`: a venda no detalhe e a locação criada. */
export type LocacaoGerada = { venda: VendaDetalhe; locacao: { id: number; codigo: string; link: string } };

export type NovaVenda = PropostaDaVenda & {
  veiculo_id: number;
  cliente_id?: number | null;
  interessado?: InteressadoDaVenda | null;
  acao: AcaoDaNovaVenda;
  motivo?: string;
};

export type EdicaoDaVenda = PropostaDaVenda & { cliente_id?: number | null; interessado?: InteressadoDaVenda | null };

// Veículos à venda: mostruário e vitrine (T-418, VEN-20 a VEN-23, docs/api/vendas.md).
export type Mostruario = S["Mostruario"];
export type CartaoDoMostruario = S["Cartao"];
export type FaixaDaVitrine = S["Faixa"];
export type ConfiguracaoDaVitrine = S["ConfiguracaoVitrine"];
export type EdicaoDaVitrine = S["PatchedConfigurarVitrine"];
export type SelecaoDaVitrine = S["SelecaoCriada"];

/** VEN-29: a seção "Modalidade" da Nova venda. */
export type ModalidadesDaVenda = S["Modalidades"];
