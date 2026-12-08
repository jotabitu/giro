// Meu perfil, avisos, atividade e sino na API real (docs/api/perfil.md, T-538). Tudo no host da empresa; o token de suporte recebe 403 `PLT-07`.
import { definirAccess, http } from "./http";
import type {
  AtividadeRecente,
  AparelhoConectado,
  AvisoDoPerfil,
  CorpoDosDadosPessoais,
  GrupoDeAviso,
  ListaDeNotificacoes,
  NovoAutenticador,
  TemaDaPessoa,
  TrocaDeEmailPedida,
} from "./tipos-perfil";
import type { Eu } from "./tipos";

export const perfilApi = {
  /** "Salvar alterações" (`USR-11`). 200: o `eu` novo. */
  salvarDados(corpo: CorpoDosDadosPessoais): Promise<Eu> {
    return http.patch<Eu>("/api/auth/eu/", corpo);
  },
  /** Muda na hora, sem "Salvar" (`USR-16`). */
  mudarTema(tema: TemaDaPessoa): Promise<{ tema: TemaDaPessoa }> {
    return http.patch<{ tema: TemaDaPessoa }>("/api/auth/eu/tema/", { tema });
  },

  /** `multipart/form-data`, campo `arquivo`. 200: o `eu` novo (`USR-15`). */
  trocarFoto(arquivo: File): Promise<Eu> {
    const form = new FormData();
    form.append("arquivo", arquivo);
    return http.put<Eu>("/api/auth/eu/foto/", form);
  },
  removerFoto(): Promise<void> {
    return http.delete<void>("/api/auth/eu/foto/");
  },

  /** Pede senha e, para quem tem autenticador, 2 etapas recentes (403 `2fa_recente`: quem chama reconfirma). */
  pedirTrocaDeEmail(corpo: { email_novo: string; senha: string }): Promise<TrocaDeEmailPedida> {
    return http.post<TrocaDeEmailPedida>("/api/auth/eu/email/", corpo);
  },
  cancelarTrocaDeEmail(): Promise<void> {
    return http.delete<void>("/api/auth/eu/email/");
  },
  /** Público: o token vai no corpo, nunca na URL. 410 `link_expirado`, 409 `email_em_uso`. */
  confirmarEmail(token: string): Promise<{ mensagem: string }> {
    return http.post<{ mensagem: string }>("/api/auth/eu/email/confirmar/", { token }, { semSessao: true });
  },

  /** 204. As outras sessões da pessoa são encerradas (`USR-13`). */
  trocarSenha(corpo: { senha_atual: string; senha_nova: string }): Promise<void> {
    return http.post<void>("/api/auth/senha/trocar/", corpo);
  },

  // 2 etapas: ligar, trocar de aparelho, gerar códigos, desligar (`USR-13`, ADR 0032). Trocar, gerar e desligar pedem 2 etapas recentes.
  configurarAutenticador(): Promise<NovoAutenticador> {
    return http.post<NovoAutenticador>("/api/auth/2fa/configurar/");
  },
  /** Na troca de aparelho a API devolve um `access` novo (as outras sessões saem): guarda-o, senão esta sessão cai no próximo pedido. */
  async ativarAutenticador(codigo: string): Promise<{ codigos_recuperacao: string[]; access?: string }> {
    const r = await http.post<{ codigos_recuperacao: string[]; access?: string }>("/api/auth/2fa/ativar/", { codigo });
    if (r.access) definirAccess(r.access);
    return r;
  },
  novosCodigosDeRecuperacao(senha: string): Promise<{ codigos_recuperacao: string[] }> {
    return http.post<{ codigos_recuperacao: string[] }>("/api/auth/2fa/codigos-recuperacao/", { senha });
  },
  desligarDuasEtapas(senha: string): Promise<void> {
    return http.post<void>("/api/auth/2fa/desativar/", { senha });
  },

  aparelhos(): Promise<{ resultados: AparelhoConectado[] }> {
    return http.get<{ resultados: AparelhoConectado[] }>("/api/auth/sessoes/");
  },
  desconectar(id: number): Promise<void> {
    return http.post<void>(`/api/auth/sessoes/${id}/encerrar/`);
  },
  sairDosOutros(): Promise<void> {
    return http.post<void>("/api/auth/sessoes/encerrar-outras/");
  },

  avisos(): Promise<{ resultados: AvisoDoPerfil[] }> {
    return http.get<{ resultados: AvisoDoPerfil[] }>("/api/auth/eu/avisos/");
  },
  mudarAviso(grupo: GrupoDeAviso, ligado: boolean): Promise<{ resultados: AvisoDoPerfil[] }> {
    return http.patch<{ resultados: AvisoDoPerfil[] }>("/api/auth/eu/avisos/", { grupo, ligado });
  },
  atividade(): Promise<AtividadeRecente> {
    return http.get<AtividadeRecente>("/api/auth/eu/atividade/");
  },

  // Sino (`AUT-22`)
  notificacoes(f: { nao_lidas?: boolean; pagina?: number } = {}): Promise<ListaDeNotificacoes> {
    return http.get<ListaDeNotificacoes>("/api/notificacoes/", { ...(f.nao_lidas ? { nao_lidas: "true" } : {}), ...(f.pagina ? { pagina: f.pagina } : {}) });
  },
  lerNotificacao(id: number): Promise<void> {
    return http.post<void>(`/api/notificacoes/${id}/ler/`);
  },
  lerTodasAsNotificacoes(): Promise<void> {
    return http.post<void>("/api/notificacoes/ler-todas/");
  },
};
