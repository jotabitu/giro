// Tipos do painel da plataforma (docs/api/plataforma.md, T-525 leva 1), a partir do cliente gerado do OpenAPI.
// Só o que o OpenAPI não diz (a união das funções, o corpo do login e do convite) fica escrito aqui.
import type { components, operations } from "./schema";

type S = components["schemas"];

export type FuncaoPlataforma = "dono" | "suporte" | "financeiro" | "sucesso";

/** `eu.pode` (PLT-09): o que a pessoa pode fazer. A tela só lê; nunca repete a tabela de funções. */
export type PodePlataforma = S["Pode"];
export type UsuarioPlataforma = S["UsuarioDaPlataforma"];
export type ItemMenuPlataforma = S["ItemDoMenu"];
export type GrupoMenuPlataforma = S["GrupoDoMenu"];
export type NavegacaoPlataforma = S["NavegacaoDaPlataforma"];

/** `GET auth/eu/`: o `usuario` do login mais o estado do autenticador e o menu pronto. */
export type EuPlataforma = S["Eu"];

export type RespostaEntrarPlataforma =
  | { etapa?: undefined; access: string; usuario: UsuarioPlataforma; codigos_recuperacao?: string[] }
  | { etapa: "configurar_2fa"; token_pre_2fa: string };

export type Configurar2faPlataforma = { otpauth_uri: string; chave: string | null };

export type ConvitePlataforma = {
  email: string;
  nome: string;
  funcao: FuncaoPlataforma;
  expira_em: string;
};

export type ContadoresPlataforma = S["ContadoresDaPlataforma"];

/** O código das 2 etapas: o do autenticador ou, para quem perdeu o acesso a ele, um de recuperação. */
export type CorpoDoCodigoPlataforma = { codigo: string } | { codigo_recuperacao: string };

// Visão geral (PLT-10, IMP-05)
export type VisaoGeralPlataforma = S["VisaoGeral"];
export type CartaoPrecisamDeVoce = S["CartaoPrecisamDeVoce"];
export type EtapaDoFunil = S["EtapaDoFunil"];

// Empresas
export type SituacaoDaEmpresa = S["Situacao"];
export type EmpresaDaLista = S["EmpresaLista"];
export type ListaDeEmpresas = S["ListaDeEmpresas"];
export type ContagensDeEmpresas = S["Contagens"];
export type DetalheDaEmpresa = S["EmpresaDetalhe"];
export type AcoesDaEmpresa = S["Acoes"];
export type FiltroDeEmpresas = NonNullable<operations["plataforma_empresas_list"]["parameters"]["query"]> & { cursor?: string };
export type SituacaoDaAba = NonNullable<FiltroDeEmpresas["situacao"]>;

export type PlanoDaPlataforma = S["Plano"];

// Entrar como suporte (PLT-07)
export type PedidoDeAcessoDeSuporte = S["AbrirAcesso"];
export type AcessoDeSuporteAberto = S["AcessoAberto"];

// Auditoria da plataforma (AUD-03)
export type ListaDeEventosDaPlataforma = S["ListaDeEventosDaPlataforma"];
export type EventoDaPlataforma = S["EventoDaPlataforma"];
export type IndicadoresDaAuditoria = S["IndicadoresDaAuditoria"];
export type FiltroDaAuditoriaDaPlataforma = NonNullable<operations["plataforma_auditoria_eventos_list"]["parameters"]["query"]> & { cursor?: string };
export type CategoriaDaAuditoriaDaPlataforma = NonNullable<FiltroDaAuditoriaDaPlataforma["categoria"]>;

// Ações sobre a empresa e criar empresa (T-525 leva 2, docs/api/plataforma.md, "Ações sobre a empresa" e "POST empresas/").
// PROVISÓRIO: escritos do contrato enquanto o OpenAPI do PR do backend não chega. Quando chegar, rode `npm run api:gerar` e troque por `S["..."]`.
import type { SituacaoDoCnpj, Subdominio } from "./tipos-compra";

/** `GET planos/` ganha `a_venda` na leva 2 (PLT-11): Criar empresa oferece só os planos com `a_venda` verdadeiro. */
export type PlanoComVenda = PlanoDaPlataforma & { a_venda?: boolean };

export type CicloDoPainel = "mensal" | "anual";
export type MotivoDaAcao = { codigo: string; rotulo: string };
export type PrimeiraFatura = { vencimento: string; valor_centavos: number };

/** `pode` da leva 2: a chave `criar_empresa` é só do Dono; sem ela (API antiga), a tela não mostra "Criar empresa". */
export type PodeComCriarEmpresa = PodePlataforma & { criar_empresa?: boolean };

/** Suspensão no detalhe (`suspensao`): `null` fora da `suspensa`; `desde` é nulo nas suspensas de antes da migração. */
export type SuspensaoDaEmpresa = { motivo: string; rotulo: string; desde: string | null };
export type DetalheDaEmpresaL2 = DetalheDaEmpresa & { suspensao?: SuspensaoDaEmpresa | null };

export type OpcaoDeExtensao = { dias: 3 | 7 | 14; novo_fim: string; primeira_fatura: PrimeiraFatura };
export type OpcoesDeEstenderTeste = { teste_fim: string; opcoes: OpcaoDeExtensao[]; motivos: MotivoDaAcao[] };
export type PedidoDeEstenderTeste = { dias: OpcaoDeExtensao["dias"]; motivo: string; detalhe: string };

export type OpcoesDeSuspender = { motivos: (MotivoDaAcao & { dica?: string })[]; confirmacao: { nome: string } };
export type PedidoDeSuspender = { motivo: string; detalhe: string; nome_confirmacao: string };

export type PedidoDeReativar = { motivo: string };

export type PlanoParaMudarNoPainel = {
  id: number;
  nome: string;
  atual: boolean;
  preco_centavos: Record<CicloDoPainel, number>;
  limites: { veiculos: number | null; filiais: number | null; usuarios: number | null };
  cabe: boolean;
  nao_cabe: string | null;
};
export type CicloAgendado = { plano: { id: number; nome: string }; ciclo: CicloDoPainel; vale_em: string; texto: string };
export type OpcoesDeMudarPlano = {
  empresa: { id: number; nome_exibicao: string; status: string };
  atual: { plano: { id: number; nome: string }; ciclo: CicloDoPainel; preco_contratado_centavos: number };
  resumo: string;
  ciclo_agendado: CicloAgendado | null;
  planos: PlanoParaMudarNoPainel[];
  aviso: string;
};
export type PedidoDeSimulacao = { plano_id: number; ciclo: CicloDoPainel };
export type SimulacaoDaMudanca = {
  tipo: "upgrade" | "downgrade" | "ciclo" | "desfazer_ciclo";
  vale_em: string;
  preco_novo_centavos: number;
  diferenca_centavos: number;
  fatura_diferenca: { valor_centavos: number; vencimento: string; descricao: string } | null;
  proxima_fatura: { vencimento: string; valor_centavos: number; descricao: string } | null;
  mensagem: string;
};
export type PedidoDeMudarPlano = PedidoDeSimulacao & { motivo: string; confirmar_valor_centavos: number };
export type RespostaDeMudarPlano = { mensagem: string; empresa: DetalheDaEmpresaL2 };

export type ResponsavelDaNovaEmpresa = { nome: string; email: string; celular: string; aceita_whatsapp: boolean };
export type PedidoDeCriarEmpresa = {
  razao_social: string;
  nome_exibicao: string;
  cnpj: string;
  subdominio: string;
  cidade?: string;
  uf?: string;
  plano_id: number;
  ciclo: CicloDoPainel;
  administrador: ResponsavelDaNovaEmpresa;
};
export type PedidoDeEmpresaCriado = { pedido: { chave: string; status: "criando" } };
export type AndamentoDoPedidoDoPainel = {
  status: "criando" | "pronto" | "falhou";
  administrador?: { nome: string; email: string };
  empresa?: { id: number; nome_exibicao: string; endereco: string };
  passos?: { passo: string; texto: string; feito_em: string | null }[];
  mensagem?: string;
};
export type SituacaoDoCnpjDoPainel = SituacaoDoCnpj;
export type EnderecoDaNovaEmpresa = Subdominio;
