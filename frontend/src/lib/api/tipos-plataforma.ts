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
