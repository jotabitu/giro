// Tipos dos planos no painel (docs/api/plataforma.md, "Planos", rodada de planos e preços da T-525, ADR 0047), a partir do cliente gerado.
// O OpenAPI marca como opcionais os campos que têm padrão no serializer, mas a API sempre os manda: `Required` diz isso à tela.
import type { components } from "./schema";

type S = components["schemas"];

/** `GET planos/`: um plano na lista. `limite_*` nulo é "sem limite". O anual (`preco_anual_centavos`) é calculado pela API. */
export type PlanoDoPainel = Required<S["Plano"]>;

/** `GET planos/`: os planos e os nomes dos módulos (`rotulos_recursos`), que a tela não guarda. */
export type ListaDePlanosDoPainel = Omit<S["ListaDePlanos"], "resultados"> & { resultados: PlanoDoPainel[] };

/** `GET planos/{id}/`: o plano com o que não pode mudar e por quê (`travas`) e a frase do preço, pronta (nula, sem empresas). Só quem tem `planos_e_precos`. */
export type DetalheDoPlano = Required<S["PlanoDetalhe"]>;

export type RecursoDoPlano = S["RecursosEnum"];

/** Corpo do `POST planos/` sem o `duplicado_de`. */
export type CorpoDoPlano = Required<Omit<S["CriarPlano"], "duplicado_de">>;

export type PedidoDeCriarPlano = S["CriarPlano"];
/** O `PATCH` leva só o que mudou, mais o `atualizado_em` que a tela abriu (obrigatório, 409 `plano_mudou`). */
export type PedidoDeEditarPlano = Omit<S["PatchedEditarPlano"], "atualizado_em"> & { atualizado_em: string };

/** 201 do `POST` e 200 do `PATCH`: a frase de sucesso, pronta, e o plano como ficou. */
export type PlanoSalvo = { mensagem: string; plano: DetalheDoPlano };
