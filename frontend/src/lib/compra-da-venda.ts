// A locação com compra na negociação da venda (VEN-29, VEN-30, T-543, docs/api/vendas.md). A tela só converte o que a pessoa
// digita em centavos e em percentual; parcela, financiado, recebe pela moto, juros, lucro e margem vêm da API (`simular`).
import type { CondicoesDaCompra, VendaDetalhe } from "@/lib/api";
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
