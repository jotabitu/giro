// Tipos da importação por planilha, a partir do cliente gerado (docs/api/importacao.md).
import type { components } from "./schema";

type S = components["schemas"];

export type TipoDeImportacao = S["TipoImportacaoEnum"];
export type StatusDaImportacao = S["StatusImportacaoEnum"];
export type StatusDaLinha = S["StatusLinhaImportacaoEnum"];
export type Importacao = S["Importacao"];
export type LinhaDaImportacao = S["Linha"];
export type ErroDaLinha = S["ErroDaLinha"];
export type NovaImportacao = { tipo: TipoDeImportacao; arquivo: File; filial_id?: number; origem?: "tela" | "implantacao" };
export type ColunasDaImportacao = S["ColunasDaImportacao"];
export type LigacaoDeColuna = S["Ligacao"];
export type ResumoDaImportacao = S["ResumoDaImportacao"];
/** IMP-08 (T-522): "Veículo de cada modelo", com o `tipo_veiculo` que a API vai gravar. */
export type ModeloDaImportacao = S["ModeloDaImportacao"];
export type ModeloEscolhido = S["ModeloEscolhido"];
/** Antes do envio de veículos: a filial (a única ativa ou a escolhida) e se dá para importar. */
export type PreparoDaImportacao = S["Preparo"];
