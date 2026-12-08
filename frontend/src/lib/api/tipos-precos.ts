// Tipos dos extras da locação e das simulações, a partir do cliente gerado do OpenAPI (docs/api/veiculos.md "Extras", docs/api/locacoes.md).
import type { components } from "./schema";

type S = components["schemas"];

export type ExtraDePreco = S["Extra"];
export type CorpoDoExtra = S["ExtraEntrada"];
export type CobrancaDoExtra = S["CobrancaEnum"];

