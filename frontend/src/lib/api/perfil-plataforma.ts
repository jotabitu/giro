// Meu perfil, avisos, atividade e sino do painel na API real (docs/api/plataforma.md, "Meu perfil e sino do painel", T-539).
// Mesmos nomes e formas de perfil.ts (locadora), no prefixo /api/plataforma/ e com o cliente do painel.
import { definirAccessDoPainel, httpPainel } from "./http-painel";
import type { AtividadeRecente, AvisoDoPerfil, ListaDeAparelhos, ListaDeNotificacoes, NovoAutenticador, TemaDaPessoa, TrocaDeEmailPedida } from "./tipos-perfil";
import type { EuDoPainel } from "./tipos-perfil-plataforma";

type CorpoDosDados = { nome: string; celular: string; forma_de_tratamento: string };

export const perfilDaPlataformaApi = {
  salvarDados(corpo: CorpoDosDados): Promise<EuDoPainel> {
    return httpPainel.patch<EuDoPainel>("/api/plataforma/auth/eu/", corpo);
  },
  mudarTema(tema: TemaDaPessoa): Promise<{ tema: TemaDaPessoa }> {
    return httpPainel.patch<{ tema: TemaDaPessoa }>("/api/plataforma/auth/eu/tema/", { tema });
  },
  trocarFoto(arquivo: File): Promise<EuDoPainel> {
    const form = new FormData();
    form.append("arquivo", arquivo);
    return httpPainel.put<EuDoPainel>("/api/plataforma/auth/eu/foto/", form);
  },
  removerFoto(): Promise<void> {
    return httpPainel.delete<void>("/api/plataforma/auth/eu/foto/");
  },

  pedirTrocaDeEmail(corpo: { email_novo: string; senha: string }): Promise<TrocaDeEmailPedida> {
    return httpPainel.post<TrocaDeEmailPedida>("/api/plataforma/auth/eu/email/", corpo);
  },
  cancelarTrocaDeEmail(): Promise<void> {
    return httpPainel.delete<void>("/api/plataforma/auth/eu/email/");
  },
  /** Público: o token vai no corpo, nunca na URL. */
  confirmarEmail(token: string): Promise<{ mensagem: string }> {
    return httpPainel.post<{ mensagem: string }>("/api/plataforma/auth/eu/email/confirmar/", { token }, { semSessao: true });
  },

  trocarSenha(corpo: { senha_atual: string; senha_nova: string }): Promise<void> {
    return httpPainel.post<void>("/api/plataforma/auth/senha/trocar/", corpo);
  },

  // 2 etapas: no painel são sempre obrigatórias; só trocar de aparelho e gerar códigos novos.
  configurarAutenticador(): Promise<NovoAutenticador> {
    return httpPainel.post<NovoAutenticador>("/api/plataforma/auth/2fa/configurar/");
  },
  /** A troca devolve um `access` novo (as outras sessões saem): guarda-o, senão esta sessão cai no próximo pedido. */
  async ativarAutenticador(codigo: string): Promise<{ codigos_recuperacao: string[]; access?: string }> {
    const r = await httpPainel.post<{ codigos_recuperacao: string[]; access?: string }>("/api/plataforma/auth/2fa/ativar/", { codigo });
    if (r.access) definirAccessDoPainel(r.access);
    return r;
  },
  novosCodigosDeRecuperacao(senha: string): Promise<{ codigos_recuperacao: string[] }> {
    return httpPainel.post<{ codigos_recuperacao: string[] }>("/api/plataforma/auth/2fa/codigos-recuperacao/", { senha });
  },
  /** Não existe no painel (PLT-08). Só para o contrato comum da tela; a tela nunca o oferece. */
  desligarDuasEtapas(): Promise<void> {
    return Promise.reject(new Error("As 2 etapas são obrigatórias para a equipe Giro."));
  },

  aparelhos(): Promise<ListaDeAparelhos> {
    return httpPainel.get<ListaDeAparelhos>("/api/plataforma/auth/sessoes/");
  },
  desconectar(id: number): Promise<void> {
    return httpPainel.post<void>(`/api/plataforma/auth/sessoes/${id}/encerrar/`);
  },
  sairDosOutros(): Promise<void> {
    return httpPainel.post<void>("/api/plataforma/auth/sessoes/encerrar-outras/");
  },

  avisos(): Promise<{ resultados: AvisoDoPerfil[] }> {
    return httpPainel.get<{ resultados: AvisoDoPerfil[] }>("/api/plataforma/auth/eu/avisos/");
  },
  mudarAviso(grupo: string, ligado: boolean): Promise<{ resultados: AvisoDoPerfil[] }> {
    return httpPainel.patch<{ resultados: AvisoDoPerfil[] }>("/api/plataforma/auth/eu/avisos/", { grupo, ligado });
  },
  atividade(): Promise<AtividadeRecente> {
    return httpPainel.get<AtividadeRecente>("/api/plataforma/auth/eu/atividade/");
  },

  // Sino (PLT-23)
  notificacoes(f: { nao_lidas?: boolean; pagina?: number } = {}): Promise<ListaDeNotificacoes> {
    return httpPainel.get<ListaDeNotificacoes>("/api/plataforma/notificacoes/", { ...(f.nao_lidas ? { nao_lidas: "true" } : {}), ...(f.pagina ? { pagina: f.pagina } : {}) });
  },
  lerNotificacao(id: number): Promise<void> {
    return httpPainel.post<void>(`/api/plataforma/notificacoes/${id}/ler/`);
  },
  lerTodasAsNotificacoes(): Promise<void> {
    return httpPainel.post<void>("/api/plataforma/notificacoes/ler-todas/");
  },
};
