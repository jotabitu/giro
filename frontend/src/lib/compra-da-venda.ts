// A locação com compra na negociação da venda (VEN-29, VEN-30, T-543, docs/api/vendas.md). A tela só converte o que a pessoa
// digita em centavos e em percentual; parcela, financiado, recebe pela moto, juros, lucro e margem vêm da API (`simular`).
import type { CondicoesDaCompra, ParcelamentoDaVenda, VendaDetalhe } from "@/lib/api";
import { dinheiro } from "@/lib/formatos";
import { centavosDoCampo, inteiroDoCampo, percentualDoCampo, textoDoPercentual } from "@/lib/precos-veiculo";

export type PeriodicidadeDaCompra = "diaria" | "semanal" | "quinzenal" | "mensal";
export type ModoDaCompra = "calcular" | "digitar";
export type ModalidadeDaVenda = "venda" | "locacao_compra";

/** O que está nos campos das condições, como texto. */
export type CondicoesDigitadas = {
  periodicidade: PeriodicidadeDaCompra;
  parcelas: string;
  entrada: string;
  juros: string;
  modo: ModoDaCompra;
  parcelaMoto: string;
  adicional: string;
  caucao: string;
};

export const CONDICOES_VAZIAS: CondicoesDigitadas = { periodicidade: "semanal", parcelas: "", entrada: "", juros: "", modo: "calcular", parcelaMoto: "", adicional: "", caucao: "" };

/** `calculo.compra` do detalhe e do `simular` (o schema o declara como `unknown`). Custo, lucro e margem só vêm para quem vê custo (USR-09). */
export type CompraSimulada = {
  financiado_centavos: number;
  meses_do_prazo: string;
  taxa_periodo_pct: string;
  juros_mes_pct: string;
  modo: ModoDaCompra;
  parcela_moto_centavos: number;
  adicional_centavos: number;
  parcela_cliente_centavos: number;
  entrada_centavos: number;
  caucao_centavos: number;
  recebe_pela_moto_centavos: number;
  juros_no_prazo_centavos: number;
  nas_periodicidades: { periodicidade: PeriodicidadeDaCompra; parcelas: number; parcela_cliente_centavos: number }[];
  pede_confirmacao_juros: boolean;
  confirmacao_juros_texto: string | null;
  aviso_juros?: string | null;
  pago_na_moto_centavos?: number | null;
  lucro_centavos?: number | null;
  margem_sobre_pago_pct?: string | null;
  sem_custo_compra?: boolean;
  venda_abaixo_do_pago?: boolean;
  alerta?: string | null;
};

export const compraSimulada = (calculo: { compra?: unknown } | null | undefined): CompraSimulada | null => (calculo?.compra as CompraSimulada | null | undefined) ?? null;

/** O que a API grava em `condicoes_compra` do detalhe (`unknown` no schema). */
type CondicoesGravadas = CondicoesDaCompra & { juros_confirmados?: { juros_mes_pct: string } | null };

export function condicoesDaVenda(v?: VendaDetalhe): CondicoesDigitadas {
  const c = v?.condicoes_compra as CondicoesGravadas | null | undefined;
  if (!c) return CONDICOES_VAZIAS;
  const modo = c.modo === "digitar" ? "digitar" : "calcular";
  return {
    periodicidade: c.periodicidade ?? "semanal",
    parcelas: c.parcelas ? String(c.parcelas) : "",
    entrada: c.entrada_centavos != null ? dinheiro(c.entrada_centavos) : "",
    juros: c.juros_mes_pct ? textoDoPercentual(c.juros_mes_pct) : "",
    modo,
    parcelaMoto: modo === "digitar" && c.parcela_moto_centavos != null ? dinheiro(c.parcela_moto_centavos) : "",
    adicional: c.adicional_centavos != null ? dinheiro(c.adicional_centavos) : "",
    caucao: c.caucao_centavos != null ? dinheiro(c.caucao_centavos) : "",
  };
}

/** O corpo de `condicoes_compra`: só o que foi digitado vai; a API diz o que falta (400 no campo ou `erros` do simular). */
export function condicoesParaCorpo(c: CondicoesDigitadas): CondicoesDaCompra {
  const corpo: CondicoesDaCompra = { periodicidade: c.periodicidade, modo: c.modo };
  const parcelas = inteiroDoCampo(c.parcelas);
  if (parcelas) corpo.parcelas = parcelas;
  corpo.entrada_centavos = centavosDoCampo(c.entrada) ?? 0;
  corpo.adicional_centavos = centavosDoCampo(c.adicional) ?? 0;
  corpo.caucao_centavos = centavosDoCampo(c.caucao) ?? 0;
  if (c.modo === "calcular") {
    const juros = percentualDoCampo(c.juros);
    if (juros) corpo.juros_mes_pct = juros;
  } else {
    const parcela = centavosDoCampo(c.parcelaMoto);
    if (parcela) corpo.parcela_moto_centavos = parcela;
  }
  return corpo;
}

/** "Preço de tabela" digitado, em centavos; vazio vai nulo. */
export const precoDigitado = (t: string): number | null => centavosDoCampo(t) ?? null;

// ---------------------------------------------------------------- Entrada + parcelas da venda normal (VEN-04, T-544)
// As mesmas condições da `VEN-30` (periodicidade, parcelas, entrada, juros, modo), sem adicional e sem caução. A tela só
// converte o que se digita; parcela, financiado, juros ao ano, total a prazo, lucro e margem vêm da API (`calculo.parcelamento`).

/** Os campos da entrada + parcelas, vazios: juros em 0,00% (ponto T-544 · 3); mensal, como as vendas de antes. */
export const PARCELAMENTO_VAZIO: CondicoesDigitadas = { ...CONDICOES_VAZIAS, periodicidade: "mensal", juros: "0,00%" };

/** `calculo.parcelamento` do detalhe e do `simular` (o schema o declara como `unknown`). Custo, lucro e margem só vêm para quem vê custo (USR-09). */
export type ParcelamentoSimulado = {
  periodicidade: PeriodicidadeDaCompra;
  parcelas: number;
  modo: ModoDaCompra;
  entrada_centavos: number;
  financiado_centavos: number;
  juros_mes_pct: string;
  juros_ano_pct: string;
  meses_do_prazo: string;
  taxa_periodo_pct: string;
  parcela_centavos: number;
  ultima_parcela_centavos: number;
  total_a_prazo_centavos: number;
  juros_no_prazo_centavos: number;
  primeiro_vencimento_texto: string | null;
  nas_periodicidades: { periodicidade: PeriodicidadeDaCompra; parcelas: number; parcela_centavos: number }[];
  pede_confirmacao_juros: boolean;
  confirmacao_juros_texto: string | null;
  aviso_juros?: string | null;
  pago_na_moto_centavos?: number | null;
  lucro_centavos?: number | null;
  margem_sobre_pago_pct?: string | null;
  sem_custo_compra?: boolean;
  venda_abaixo_do_pago?: boolean;
  alerta?: string | null;
};

export const parcelamentoSimulado = (calculo: { parcelamento?: unknown } | null | undefined): ParcelamentoSimulado | null => (calculo?.parcelamento as ParcelamentoSimulado | null | undefined) ?? null;

/** O mesmo dado no formato que os componentes das condições da compra leem; adicional e caução ficam zerados. */
export const comoCompra = (p: ParcelamentoSimulado): CompraSimulada => ({
  financiado_centavos: p.financiado_centavos,
  meses_do_prazo: p.meses_do_prazo,
  taxa_periodo_pct: p.taxa_periodo_pct,
  juros_mes_pct: p.juros_mes_pct,
  modo: p.modo,
  parcela_moto_centavos: p.parcela_centavos,
  adicional_centavos: 0,
  parcela_cliente_centavos: p.parcela_centavos,
  entrada_centavos: p.entrada_centavos,
  caucao_centavos: 0,
  recebe_pela_moto_centavos: p.total_a_prazo_centavos,
  juros_no_prazo_centavos: p.juros_no_prazo_centavos,
  nas_periodicidades: p.nas_periodicidades.map((n) => ({ periodicidade: n.periodicidade, parcelas: n.parcelas, parcela_cliente_centavos: n.parcela_centavos })),
  pede_confirmacao_juros: p.pede_confirmacao_juros,
  confirmacao_juros_texto: p.confirmacao_juros_texto,
  aviso_juros: p.aviso_juros,
  pago_na_moto_centavos: p.pago_na_moto_centavos,
  lucro_centavos: p.lucro_centavos,
  margem_sobre_pago_pct: p.margem_sobre_pago_pct,
  sem_custo_compra: p.sem_custo_compra,
  venda_abaixo_do_pago: p.venda_abaixo_do_pago,
  alerta: p.alerta,
});

/** O que a API grava em `parcelamento` do detalhe (`unknown` no schema). */
type ParcelamentoGravado = ParcelamentoDaVenda & { juros_confirmados?: { juros_mes_pct: string } | null };

/** O `parcelamento` gravado nos campos; sem ele (à vista, venda nova), os campos começam vazios. */
export function parcelamentoDaVenda(v?: VendaDetalhe): CondicoesDigitadas {
  const p = v?.parcelamento as ParcelamentoGravado | null | undefined;
  if (!p) return PARCELAMENTO_VAZIO;
  const modo = p.modo === "digitar" ? "digitar" : "calcular";
  return {
    ...PARCELAMENTO_VAZIO,
    periodicidade: p.periodicidade ?? "mensal",
    parcelas: p.parcelas ? String(p.parcelas) : "",
    entrada: p.entrada_centavos ? dinheiro(p.entrada_centavos) : "",
    juros: p.juros_mes_pct ? textoDoPercentual(p.juros_mes_pct) : PARCELAMENTO_VAZIO.juros,
    modo,
    parcelaMoto: modo === "digitar" && p.parcela_centavos != null ? dinheiro(p.parcela_centavos) : "",
  };
}

/** VEN-04: os juros já confirmados na proposta gravada (a confirmação vale enquanto os juros gravados forem os mesmos). */
export const parcelamentoConfirmado = (v?: VendaDetalhe): boolean => !!(v?.parcelamento as ParcelamentoGravado | null | undefined)?.juros_confirmados;

/** O corpo de `parcelamento`: só o que foi digitado vai (entrada ausente vale 0); a API diz o que falta (400 em `parcelamento.<campo>`). */
export function parcelamentoParaCorpo(c: CondicoesDigitadas): ParcelamentoDaVenda {
  const corpo: ParcelamentoDaVenda = { periodicidade: c.periodicidade, modo: c.modo, entrada_centavos: centavosDoCampo(c.entrada) ?? 0 };
  const parcelas = inteiroDoCampo(c.parcelas);
  if (parcelas) corpo.parcelas = parcelas;
  if (c.modo === "calcular") {
    const juros = c.juros.trim() === "" ? "0.00" : percentualDoCampo(c.juros);
    if (juros) corpo.juros_mes_pct = juros;
  } else {
    const parcela = centavosDoCampo(c.parcelaMoto);
    if (parcela) corpo.parcela_centavos = parcela;
  }
  return corpo;
}
