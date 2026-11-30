// LEGADO (T-522 B2, ADR 0043): as rotas de categoria, de preço da categoria, de histórico e as listas
// de planos especiais e de compra saíram da API, e os tipos saíram do OpenAPI. A tela antiga de
// Tabelas de preço e o passo Preços do assistente ainda os usam até a F2 da T-522, que tira as
// telas e este arquivo junto. Cópia congelada do OpenAPI de antes da B2; nada novo deve importar daqui.
import type { components } from "./schema";

type S = components["schemas"];

export type PrecoEntradaLegado = {
  diaria_centavos: number;
  semanal_centavos: number;
  mensal_centavos: number;
  caucao_centavos: number;
};

export type PrecoComDataLegado = PrecoEntradaLegado & { vigente_desde: string };

export type PrecoHistoricoLegado = PrecoComDataLegado & { alterado_por: string | null; alterado_em: string };

export type PrecoCriadoLegado = PrecoHistoricoLegado & { locacoes_em_andamento_mantidas: number };

export type CategoriaLegado = {
  id: number;
  nome: string;
  tipo_veiculo: S["TipoVeiculoEnum"];
  filial: S["IdNome"] | null;
  ativo: boolean;
  modelos_resumo: string;
  veiculos: number;
  preco_vigente?: PrecoComDataLegado | null;
  proximo_preco?: PrecoComDataLegado | null;
};

export type CategoriaEntradaLegado = {
  nome: string;
  tipo_veiculo: S["TipoVeiculoEnum"];
  filial_id?: number | null;
  preco: PrecoEntradaLegado;
};

export type MudancaDePrecoLegado = {
  categoria: S["IdNome"];
  vigente_desde: string;
  campo: string;
  antes_centavos: number | null;
  depois_centavos: number;
  alterado_por: string | null;
  alterado_em: string;
};

export type RegraEnumLegado = "preco_fixo" | "desconto";

export type PlanoEspecialLegado = {
  id: number;
  nome: string;
  periodicidade: string;
  regra: string;
  preco_centavos: number | null;
  desconto_pct: string | null;
  a_partir_do_periodo: number | null;
  categorias: S["IdNomeLocacao"][];
  condicoes: string;
  locacoes_ativas: number;
  ativo: boolean;
};

export type PlanoEspecialEntradaLegado = {
  nome: string;
  periodicidade: S["PeriodicidadeEnum"];
  regra: RegraEnumLegado;
  preco_centavos?: number | null;
  desconto_pct?: string | null;
  a_partir_do_periodo?: number | null;
  categorias?: number[];
  condicoes: string;
};

export type PlanoCompraLegado = {
  id: number;
  nome: string;
  categoria: S["IdNomeLocacao"];
  periodicidade: string;
  parcelas: number;
  valor_parcela_centavos: number;
  condicoes: string;
  caucao_centavos: number;
  ultima_parcela_centavos: number;
  locacoes_ativas: number;
  ativo: boolean;
};

export type PlanoCompraEntradaLegado = {
  nome: string;
  categoria_id: number;
  periodicidade: "semanal" | "mensal";
  parcelas: number;
  valor_parcela_centavos: number;
  condicoes: string;
};
