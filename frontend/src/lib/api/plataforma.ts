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
  DetalheDaEmpresa,
  FiltroDaAuditoriaDaPlataforma,
  FiltroDeEmpresas,
  ListaDeEmpresas,
  ListaDeEventosDaPlataforma,
  PedidoDeAcessoDeSuporte,
  PlanoDaPlataforma,
  VisaoGeralPlataforma,
} from "./tipos-plataforma";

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

  empresa(id: number): Promise<DetalheDaEmpresa> {
    return httpPainel.get<DetalheDaEmpresa>(`/api/plataforma/empresas/${id}/`);
  },

  /** O `url_entrada` volta uma vez e vale para uma entrada só (PLT-07): quem chama abre e não guarda. */
  abrirAcessoDeSuporte(id: number, corpo: PedidoDeAcessoDeSuporte): Promise<AcessoDeSuporteAberto> {
    return httpPainel.post<AcessoDeSuporteAberto>(`/api/plataforma/empresas/${id}/acessos-suporte/`, corpo);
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
