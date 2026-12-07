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

// Ações sobre a empresa e criar empresa (T-525 leva 2, docs/api/plataforma.md, "Ações sobre a empresa" e "POST empresas/"), do OpenAPI do PR #818.

export type CicloDoPainel = S["CicloEnum"];
export type MotivoDaAcao = S["MotivoDaAcao"];
export type SuspensaoDaEmpresa = S["Suspensao"];

export type OpcoesDeEstenderTeste = S["OpcoesDeEstender"];
export type OpcaoDeExtensao = S["OpcaoDeEstender"];
export type PedidoDeEstenderTeste = S["EstenderEntrada"];

export type OpcoesDeSuspender = S["OpcoesDeSuspender"];
export type PedidoDeSuspender = S["SuspenderEntrada"];

export type PedidoDeReativar = S["ReativarEntrada"];

export type OpcoesDeMudarPlano = S["OpcoesDeMudarPlano"];
export type PlanoParaMudarNoPainel = S["PlanoDaMudanca"];
export type PedidoDeSimulacao = S["MudancaEntrada"];
export type SimulacaoDaMudanca = S["Simulacao"];
export type PedidoDeMudarPlano = S["ConfirmarMudancaEntrada"];
export type RespostaDeMudarPlano = S["MudancaFeita"];

export type PedidoDeCriarEmpresa = S["CriarEmpresaEntrada"];
export type PedidoDeEmpresaCriado = S["PedidoCriadoNoPainel"];
export type AndamentoDoPedidoDoPainel = S["AndamentoDoPainel"];
export type SituacaoDoCnpjDoPainel = S["SituacaoDoCnpj"];
export type EnderecoDaNovaEmpresa = S["Subdominio"];

// Faturas, cobrança e Cancelamentos (T-525 leva 2, docs/api/plataforma.md, "Faturas e cobrança · leva 2" e "Cancelamentos · leva 2").
// PROVISÓRIO: escritos do contrato enquanto o backend (t-525-l2-backend-cobranca) não publica o OpenAPI. Quando `docs/api/openapi.yaml`
// trouxer `plataforma/faturas/` e `plataforma/cancelamentos/`, troque cada tipo por `S["..."]` do cliente gerado.

export type AbaDeFaturas = "todas" | "atrasadas" | "abertas" | "pagas";
export type FormaDaFatura = "cartao" | "pix_automatico" | "boleto";

export type FiltroDeFaturas = { aba?: AbaDeFaturas; mes?: string; empresa?: number; busca?: string; forma?: FormaDaFatura; nota?: "pendente"; cursor?: string };

export type EmpresaDaFatura = { id: number; nome_exibicao: string | null; cnpj: string | null; apagada: boolean };
export type SituacaoDaFatura = { rotulo: string; detalhe: string | null; tom: string };

export type FaturaDaLista = {
  id: number;
  codigo: string;
  empresa: EmpresaDaFatura;
  plano: { id: number; nome: string } | null;
  tipo: string;
  descricao: string;
  vencimento: string;
  valor_centavos: number;
  status: "aberta" | "atrasada" | "paga" | "cancelada";
  forma: string | null;
  forma_rotulo: string | null;
  cartao_recusado: boolean;
  situacao: SituacaoDaFatura;
  pago_em: string | null;
  acoes: { cobrar: boolean; recibo: boolean };
};

export type ResumoDeFaturas = {
  recebido_centavos: number;
  faturas_pagas: number;
  faturas_do_mes: number;
  em_aberto: number;
  atrasadas: number;
  suspendem_em_3_dias: number;
  cartao_recusado: number;
  nova_tentativa_amanha: number;
};

export type ListaDeFaturasDaPlataforma = {
  mes: string;
  resumo: ResumoDeFaturas;
  contagens: Record<AbaDeFaturas, number>;
  resultados: FaturaDaLista[];
  proximo: string | null;
  anterior: string | null;
};

export type DetalheDaFatura = {
  id: number;
  codigo: string;
  empresa: EmpresaDaFatura;
  plano: { id: number; nome: string } | null;
  descricao: string;
  vencimento: string;
  valor_centavos: number;
  status: FaturaDaLista["status"];
  pagamento: { forma: string; forma_rotulo: string; pago_em: string; recibo_url: string | null } | null;
  nota: { situacao: string; rotulo: string; numero: string; url: string } | null;
  historico: { em: string; rotulo: string }[];
  acoes: { cobrar: boolean; recibo: boolean };
};

export type EnvioJaFeito = { em: string; rotulo: string };

export type CanalDaCobranca = { canal: "email"; destinatarios: string[] } | { canal: "whatsapp"; destino: string | null; vai: boolean; motivo: string | null };

export type CobrancaDaFaturaDaPlataforma = {
  id: number;
  codigo: string;
  empresa: { id: number; nome_exibicao: string | null };
  plano: { nome: string } | null;
  valor_centavos: number;
  vencimento: string;
  dias_atraso: number;
  suspensao_automatica_em: string | null;
  canais: CanalDaCobranca[];
  mensagem: string;
  ja_enviado: EnvioJaFeito[];
};

export type CobrancaEnviada = { enviado_em: string; canais: string[]; ja_enviado: EnvioJaFeito[] };

export type PreviaDoLote = {
  faturas: { id: number; codigo: string; empresa: { id: number; nome_exibicao: string | null }; dias_atraso: number; valor_centavos: number }[];
  total_centavos: number;
};
export type LoteCobrado = { enviadas: number; ignoradas: { id: number; codigo: string; motivo: string }[] };

export type CancelamentosDoMes = {
  mes: string;
  taxa: { taxa_percentual: string | null; cancelamentos: number; empresas_pagantes: number | null };
  receita_que_sai: { valor_centavos: number; empresas: number };
  saindo: {
    empresa: { id: number; nome_exibicao: string | null };
    plano: { id: number; nome: string } | null;
    meses_de_casa: number;
    cancela_em: string;
    rotulo: string;
    valor_mensal_centavos: number | null;
    motivo: { codigo: string; rotulo: string } | null;
  }[];
  por_que_cancelam: { cancelamentos: number; motivos: { codigo: string; rotulo: string; empresas: number; percentual: string | null }[] };
  quando_saem: { cancelamentos: number; faixas: { faixa: string; rotulo: string; empresas: number; percentual: string | null }[] };
};
