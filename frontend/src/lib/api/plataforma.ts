// Painel da plataforma na API real (docs/api/plataforma.md, T-525 leva 1): login com 2 etapas, sessão, convite, menu e contadores.
// A sessão é a do painel (http-painel.ts), separada da da empresa. Rotas no host admin, sempre em /api/plataforma/.
import { chamarPainel, definirAccessDoPainel, httpPainel, renovarAccessDoPainel } from "./http-painel";
import type {
  Configurar2faPlataforma,
  CorpoDoCodigoPlataforma,
  ContadoresPlataforma,
  ConvitePlataforma,
  EuPlataforma,
  RespostaEntrarPlataforma,
  AcessoDeSuporteAberto,
  AndamentoDoPedidoDoPainel,
  CancelamentosDoMes,
  CobrancaDaFaturaDaPlataforma,
  CobrancaEnviada,
  DetalheDaFatura,
  FiltroDeFaturas,
  ListaDeFaturasDaPlataforma,
  LoteCobrado,
  PreviaDoLote,
  DetalheDaEmpresa,
  EnderecoDaNovaEmpresa,
  FiltroDaAuditoriaDaPlataforma,
  FiltroDeEmpresas,
  ListaDeEmpresas,
  ListaDeEventosDaPlataforma,
  OpcoesDeEstenderTeste,
  OpcoesDeMudarPlano,
  OpcoesDeSuspender,
  PedidoDeAcessoDeSuporte,
  PedidoDeCriarEmpresa,
  PedidoDeEmpresaCriado,
  PedidoDeEstenderTeste,
  PedidoDeMudarPlano,
  PedidoDeReativar,
  PedidoDeSimulacao,
  PedidoDeSuspender,
  PlanoDaPlataforma,
  RespostaDeMudarPlano,
  SimulacaoDaMudanca,
  SituacaoDoCnpjDoPainel,
  VisaoGeralPlataforma,
} from "./tipos-plataforma";
import type { DetalheDoPlano, ListaDePlanosDoPainel, PedidoDeCriarPlano, PedidoDeEditarPlano, PlanoSalvo } from "./tipos-planos-plataforma";

/** O login pronto traz `access` e não traz `etapa` (só a configuração das 2 etapas traz); guarda o access de quem terminou o login (o refresh já foi para o cookie). */
function guardar(r: RespostaEntrarPlataforma): RespostaEntrarPlataforma {
  if ("access" in r) definirAccessDoPainel(r.access);
  return r;
}

/** A chave para digitar à mão vem da própria `otpauth_uri` (`?secret=`); a API não manda os dois. */
export function chaveDaUri(uri: string): string | null {
  try {
    return new URL(uri).searchParams.get("secret");
  } catch {
    return null;
  }
}

export const plataformaApi = {
  /**
   * E-mail, senha e código de uma vez: o backend faz as duas etapas na mesma chamada. Sem `aparelho`: no painel a sessão
   * tem prazo próprio (1 hora sem uso, 12 horas no total) e a API ignora o campo (ADR 0046, item 2).
   */
  async entrar(corpo: { email: string; senha: string } & CorpoDoCodigoPlataforma): Promise<RespostaEntrarPlataforma> {
    return guardar(await httpPainel.post<RespostaEntrarPlataforma>("/api/plataforma/auth/entrar/", corpo, { semSessao: true }));
  },

  async configurar2fa(tokenPre: string): Promise<Configurar2faPlataforma> {
    const r = await httpPainel.post<{ otpauth_uri: string }>("/api/plataforma/auth/2fa/configurar/", undefined, { token: tokenPre });
    return { otpauth_uri: r.otpauth_uri, chave: chaveDaUri(r.otpauth_uri) };
  },

  async verificar2fa(tokenPre: string, corpo: CorpoDoCodigoPlataforma): Promise<RespostaEntrarPlataforma> {
    return guardar(await httpPainel.post<RespostaEntrarPlataforma>("/api/plataforma/auth/2fa/verificar/", corpo, { token: tokenPre }));
  },

  /** Reconfirma as 2 etapas sem sair do painel (ADR 0046, item 5) e troca o access em memória pelo que traz `auth_time` novo. */
  async reconfirmar2fa(corpo: CorpoDoCodigoPlataforma): Promise<void> {
    const { access } = await httpPainel.post<{ access: string }>("/api/plataforma/auth/2fa/reconfirmar/", corpo);
    definirAccessDoPainel(access);
  },

  async renovar(): Promise<{ access: string }> {
    return { access: await renovarAccessDoPainel() };
  },

  eu(): Promise<EuPlataforma> {
    return httpPainel.get<EuPlataforma>("/api/plataforma/auth/eu/");
  },

  async sair(): Promise<void> {
    try {
      await chamarPainel<void>("POST", "/api/plataforma/auth/sair/", { comCookie: true });
    } finally {
      definirAccessDoPainel(null);
    }
  },

  contadores(): Promise<ContadoresPlataforma> {
    return httpPainel.get<ContadoresPlataforma>("/api/plataforma/contadores/");
  },

  visaoGeral(): Promise<VisaoGeralPlataforma> {
    return httpPainel.get<VisaoGeralPlataforma>("/api/plataforma/visao-geral/");
  },

  empresas(f: FiltroDeEmpresas = {}): Promise<ListaDeEmpresas> {
    return httpPainel.get<ListaDeEmpresas>("/api/plataforma/empresas/", { ...f });
  },

  async planos(): Promise<PlanoDaPlataforma[]> {
    return (await httpPainel.get<{ resultados: PlanoDaPlataforma[] }>("/api/plataforma/planos/")).resultados;
  },

  // Planos e preços (PLT-21, ADR 0047). As páginas são do Dono (`pode.planos_e_precos`). Os dois envios pedem 2 etapas recentes:
  // quem chama envolve em `executarComReconfirmacao`.
  listaDePlanos(): Promise<ListaDePlanosDoPainel> {
    return httpPainel.get<ListaDePlanosDoPainel>("/api/plataforma/planos/");
  },
  plano(id: number): Promise<DetalheDoPlano> {
    return httpPainel.get<DetalheDoPlano>(`/api/plataforma/planos/${id}/`);
  },
  criarPlano(corpo: PedidoDeCriarPlano): Promise<PlanoSalvo> {
    return httpPainel.post<PlanoSalvo>("/api/plataforma/planos/", corpo);
  },
  editarPlano(id: number, corpo: PedidoDeEditarPlano): Promise<PlanoSalvo> {
    return httpPainel.patch<PlanoSalvo>(`/api/plataforma/planos/${id}/`, corpo);
  },

  empresa(id: number): Promise<DetalheDaEmpresa> {
    return httpPainel.get<DetalheDaEmpresa>(`/api/plataforma/empresas/${id}/`);
  },

  /** O `url_entrada` volta uma vez e vale para uma entrada só (PLT-07): quem chama abre e não guarda. */
  abrirAcessoDeSuporte(id: number, corpo: PedidoDeAcessoDeSuporte): Promise<AcessoDeSuporteAberto> {
    return httpPainel.post<AcessoDeSuporteAberto>(`/api/plataforma/empresas/${id}/acessos-suporte/`, corpo);
  },

  // Ações sobre a empresa, leva 2 (PLT-04, PLT-17, PLT-18). Os `POST` pedem 2 etapas recentes: quem chama envolve em `executarComReconfirmacao`.
  opcoesDeEstenderTeste(id: number): Promise<OpcoesDeEstenderTeste> {
    return httpPainel.get<OpcoesDeEstenderTeste>(`/api/plataforma/empresas/${id}/estender-teste/`);
  },
  estenderTeste(id: number, corpo: PedidoDeEstenderTeste): Promise<DetalheDaEmpresa> {
    return httpPainel.post<DetalheDaEmpresa>(`/api/plataforma/empresas/${id}/estender-teste/`, corpo);
  },
  opcoesDeSuspender(id: number): Promise<OpcoesDeSuspender> {
    return httpPainel.get<OpcoesDeSuspender>(`/api/plataforma/empresas/${id}/suspender/`);
  },
  suspender(id: number, corpo: PedidoDeSuspender): Promise<DetalheDaEmpresa> {
    return httpPainel.post<DetalheDaEmpresa>(`/api/plataforma/empresas/${id}/suspender/`, corpo);
  },
  reativar(id: number, corpo: PedidoDeReativar): Promise<DetalheDaEmpresa> {
    return httpPainel.post<DetalheDaEmpresa>(`/api/plataforma/empresas/${id}/reativar/`, corpo);
  },
  opcoesDeMudarPlano(id: number): Promise<OpcoesDeMudarPlano> {
    return httpPainel.get<OpcoesDeMudarPlano>(`/api/plataforma/empresas/${id}/mudar-plano/`);
  },
  /** Não grava nada e não pede 2 etapas recentes. */
  simularMudancaDePlano(id: number, corpo: PedidoDeSimulacao): Promise<SimulacaoDaMudanca> {
    return httpPainel.post<SimulacaoDaMudanca>(`/api/plataforma/empresas/${id}/mudar-plano/simular/`, corpo);
  },
  mudarPlano(id: number, corpo: PedidoDeMudarPlano): Promise<RespostaDeMudarPlano> {
    return httpPainel.post<RespostaDeMudarPlano>(`/api/plataforma/empresas/${id}/mudar-plano/`, corpo);
  },

  // Criar empresa pela tela (PLT-01, PLT-16, ADR 0040): a criação roda numa tarefa; a tela acompanha o pedido.
  checarCnpjDaNovaEmpresa(cnpj: string): Promise<SituacaoDoCnpjDoPainel> {
    return httpPainel.post<SituacaoDoCnpjDoPainel>("/api/plataforma/empresas/checar-cnpj/", { cnpj });
  },
  checarEnderecoDaNovaEmpresa(corpo: { subdominio: string } | { nome: string }): Promise<EnderecoDaNovaEmpresa> {
    return httpPainel.post<EnderecoDaNovaEmpresa>("/api/plataforma/empresas/checar-subdominio/", corpo);
  },
  criarEmpresa(corpo: PedidoDeCriarEmpresa): Promise<PedidoDeEmpresaCriado> {
    return httpPainel.post<PedidoDeEmpresaCriado>("/api/plataforma/empresas/", corpo);
  },
  pedidoDaNovaEmpresa(chave: string): Promise<AndamentoDoPedidoDoPainel> {
    return httpPainel.get<AndamentoDoPedidoDoPainel>(`/api/plataforma/empresas/pedidos/${encodeURIComponent(chave)}/`);
  },

  // Faturas e cobrança, leva 2 (PLT-14, PLT-19). Só o Cobrar todas atrasadas pede 2 etapas recentes: quem chama envolve em `executarComReconfirmacao`.
  faturas(f: FiltroDeFaturas = {}): Promise<ListaDeFaturasDaPlataforma> {
    return httpPainel.get<ListaDeFaturasDaPlataforma>("/api/plataforma/faturas/", { ...f });
  },
  fatura(id: number): Promise<DetalheDaFatura> {
    return httpPainel.get<DetalheDaFatura>(`/api/plataforma/faturas/${id}/`);
  },
  cobrancaDaFatura(id: number): Promise<CobrancaDaFaturaDaPlataforma> {
    return httpPainel.get<CobrancaDaFaturaDaPlataforma>(`/api/plataforma/faturas/${id}/cobrar/`);
  },
  cobrarFatura(id: number): Promise<CobrancaEnviada> {
    return httpPainel.post<CobrancaEnviada>(`/api/plataforma/faturas/${id}/cobrar/`);
  },
  atrasadasParaCobrar(): Promise<PreviaDoLote> {
    return httpPainel.get<PreviaDoLote>("/api/plataforma/faturas/cobrar-atrasadas/");
  },
  cobrarAtrasadas(ids: number[]): Promise<LoteCobrado> {
    return httpPainel.post<LoteCobrado>("/api/plataforma/faturas/cobrar-atrasadas/", { faturas: ids });
  },

  cancelamentos(mes?: string): Promise<CancelamentosDoMes> {
    return httpPainel.get<CancelamentosDoMes>("/api/plataforma/cancelamentos/", mes ? { mes } : {});
  },

  auditoria(f: FiltroDaAuditoriaDaPlataforma = {}): Promise<ListaDeEventosDaPlataforma> {
    return httpPainel.get<ListaDeEventosDaPlataforma>("/api/plataforma/auditoria/eventos/", { ...f });
  },

  consultarConvite(corpo: { token: string }): Promise<ConvitePlataforma> {
    return httpPainel.post<ConvitePlataforma>("/api/plataforma/convites/consultar/", corpo, { semSessao: true });
  },

  async aceitarConvite(corpo: { token: string; senha: string }): Promise<RespostaEntrarPlataforma> {
    return guardar(await httpPainel.post<RespostaEntrarPlataforma>("/api/plataforma/convites/aceitar/", corpo, { semSessao: true }));
  },
};
