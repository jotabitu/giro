// Tipos dos planos no painel (docs/api/plataforma.md, "Planos", rodada de planos e preços da T-525, ADR 0047).
// Escritos à mão a partir do contrato porque o OpenAPI do PR 2 do backend ainda não entrou na `develop`. Quando entrar, rode
// `npm run api:gerar` e troque este arquivo por `components["schemas"]` (os nomes abaixo ficam os mesmos).

/** `GET planos/`: um plano na lista. `limite_*` nulo é "sem limite". O anual (`preco_anual_centavos`) é calculado pela API. */
export type PlanoDoPainel = {
  id: number;
  nome: string;
  ativo: boolean;
  a_venda: boolean;
  destaque: boolean;
  ordem: number;
  preco_mensal_centavos: number;
  meses_cobrados_no_anual: number;
  preco_anual_centavos: number;
  limite_veiculos: number | null;
  limite_filiais: number | null;
  limite_usuarios: number | null;
  recursos: string[];
  descricao: string;
  inclui: string[];
  a_mais: string[];
  empresas_no_plano: number;
  atualizado_em: string;
};

/** `GET planos/`: os planos e os nomes dos módulos (`rotulos_recursos`), que a tela não guarda. */
export type ListaDePlanosDoPainel = {
  resultados: PlanoDoPainel[];
  rotulos_recursos: Record<string, string>;
  proximo: string | null;
  anterior: string | null;
};

/** `GET planos/{id}/`: o plano com o que não pode mudar e por quê. Só quem tem `planos_e_precos`. */
export type DetalheDoPlano = PlanoDoPainel & {
  travas: { empresas: number; mensagem: string | null; nome: boolean };
  /** A frase do preço, pronta. Nula quando o plano não tem empresas. */
  mensagem_do_preco: string | null;
};

/** Corpo do `POST planos/` e do `PATCH planos/{id}/` (o `PATCH` leva só o que mudou, mais `atualizado_em`). */
export type CorpoDoPlano = {
  nome: string;
  preco_mensal_centavos: number;
  meses_cobrados_no_anual: number;
  limite_veiculos: number | null;
  limite_filiais: number | null;
  limite_usuarios: number | null;
  recursos: string[];
  descricao: string;
  inclui: string[];
  a_mais: string[];
  a_venda: boolean;
  destaque: boolean;
};

export type PedidoDeCriarPlano = CorpoDoPlano & { duplicado_de?: number };
export type PedidoDeEditarPlano = Partial<CorpoDoPlano> & { atualizado_em: string };

/** 201 do `POST` e 200 do `PATCH`: a frase de sucesso, pronta, e o plano como ficou. */
export type PlanoSalvo = { mensagem: string; plano: DetalheDoPlano };
