// Tipos das Demandas do Giro (PLT-24 a PLT-28, T-543), a partir do cliente gerado.
import type { components } from "./schema";

type S = components["schemas"];

/** `GET demandas/`: versões do app, backlog, demandas, rótulos e o estado da ligação com o GitHub. */
export type QuadroDeDemandas = S["QuadroDeDemandas"];
export type ResumoDaDemanda = S["ResumoDaDemanda"];
export type VersaoDoApp = S["VersaoDoApp"];
export type StatusDeVersao = S["StatusDeVersaoEnum"];
export type OpcoesDasDemandas = S["OpcoesDasDemandas"];
export type OpcaoDasDemandas = S["Opcao"];
export type EstadoDoGit = S["EstadoDoGit"];
/** `GET demandas/{codigo}/`: a página da demanda, com comentários e o painel Git. */
export type Demanda = S["Demanda"];
export type ItemDaLinhaDoTempo = S["LinhaDoTempo"];
/** Imagem de referência da demanda, com link assinado de 15 minutos (AUD-05). */
export type ImagemDaDemanda = S["ImagemDaDemanda"];
export type ImagemEnviada = S["ImagemEnviada"];
export type CriterioDaDemanda = S["Criterio"];
export type StatusDeDemanda = S["StatusDeDemandaEnum"];
export type TipoDeDemanda = S["TipoDeDemandaEnum"];
export type PrioridadeDeDemanda = S["PrioridadeDeDemandaEnum"];

export type PedidoDeCriarDemanda = Partial<S["CriarDemanda"]> & { titulo: string };
export type PedidoDeEditarDemanda = S["PatchedEditarDemanda"];
export type PedidoDeVersao = S["NovaVersao"];
export type PedidoDeEditarVersao = S["PatchedEditarVersao"];

/** `GET demandas/configuracao/`: as versões do app e a ligação com o GitHub (o token nunca volta). */
export type ConfiguracaoDasDemandas = S["ConfiguracaoDasDemandas"];
export type LigacaoDoGit = S["LigacaoDoGit"];
export type PedidoDeLigacaoDoGit = S["PatchedEditarLigacao"];
export type TesteDoGit = S["TesteDoGit"];

export type DemandaSalva = S["DemandaSalva"];
export type MensagemDasDemandas = S["MensagemDaDemanda"];
export type SincronizacaoDoGit = S["Sincronizacao"];
