// Tipos das Tabelas de preço, a partir do cliente gerado do OpenAPI (docs/api/veiculos.md "Categorias e preços", docs/api/locacoes.md "Planos especiais").
import type { components } from "./schema";
import type * as L from "./tipos-legado-precos";

type S = components["schemas"];

// Legado até a F2 da T-522 (`tipos-legado-precos.ts`): as rotas saíram na B2.
export type CategoriaDePreco = L.CategoriaLegado;
export type PrecoDaCategoria = L.PrecoComDataLegado;
export type CorpoDoPreco = L.PrecoEntradaLegado;
/** O mesmo corpo com a data a partir da qual o preço vale (`vigente_desde` ≥ hoje, LOC-15). */
export type CorpoDoPrecoComData = CorpoDoPreco & { vigente_desde?: string };
export type PrecoGravado = L.PrecoCriadoLegado;
export type PrecoDoHistorico = L.PrecoHistoricoLegado;
export type MudancaDePreco = L.MudancaDePrecoLegado;
export type CorpoDaCategoria = Omit<L.CategoriaEntradaLegado, "preco"> & { preco?: CorpoDoPreco };
export type TipoDaCategoria = S["TipoVeiculoEnum"];

export type ExtraDePreco = S["Extra"];
export type CorpoDoExtra = S["ExtraEntrada"];
export type CobrancaDoExtra = S["CobrancaEnum"];

export type PlanoEspecialDePreco = L.PlanoEspecialLegado;
export type CorpoDoPlanoEspecial = L.PlanoEspecialEntradaLegado;
export type PeriodicidadeDoPlano = S["PeriodicidadeEnum"];
export type RegraDoPlano = L.RegraEnumLegado;
