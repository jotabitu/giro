"use client";

import { createContext, useContext, useMemo, type ReactNode } from "react";
import { useReconfirmar2fa } from "@/components/acesso/useReconfirmar2fa";
import {
  perfil,
  perfilPlataforma,
  type AtividadeRecente,
  type AvisoDoPerfil,
  type Eu,
  type EuDoPainel,
  type ListaDeAparelhos,
  type ListaDeNotificacoes,
  type NovoAutenticador,
  type TemaDaPessoa,
  type TrocaDeEmailPedida,
} from "@/lib/api";
import { rotaDoPainel } from "@/lib/host-plataforma";
import { TEXTO_DOS_AVISOS, TEXTO_DOS_AVISOS_DO_PAINEL } from "@/lib/perfil";
import { CHAVE_DO_EU as CHAVE_DA_EMPRESA, useSessao } from "@/lib/sessao";
import { CHAVE_DO_EU as CHAVE_DO_PAINEL, useSessaoDoPainel } from "@/lib/sessao-plataforma";

// De onde Meu perfil, o sino e o pé do menu tiram a pessoa, a API e os textos: a locadora (T-538) ou o painel da plataforma (T-539, PLT-22).
// A tela é a mesma; a fonte diz o que muda. Sem fonte por cima, os componentes usam a da locadora.

export type ApiDoPerfil = {
  salvarDados(corpo: { nome: string; celular: string; forma_de_tratamento: string; apelido?: string }): Promise<Eu | EuDoPainel>;
  mudarTema(tema: TemaDaPessoa): Promise<{ tema: TemaDaPessoa }>;
  trocarFoto(arquivo: File): Promise<Eu | EuDoPainel>;
  removerFoto(): Promise<void>;
  pedirTrocaDeEmail(corpo: { email_novo: string; senha: string }): Promise<TrocaDeEmailPedida>;
  cancelarTrocaDeEmail(): Promise<void>;
  confirmarEmail(token: string): Promise<{ mensagem: string }>;
  trocarSenha(corpo: { senha_atual: string; senha_nova: string }): Promise<void>;
  configurarAutenticador(): Promise<NovoAutenticador>;
  ativarAutenticador(codigo: string): Promise<{ codigos_recuperacao: string[]; access?: string }>;
  novosCodigosDeRecuperacao(senha: string): Promise<{ codigos_recuperacao: string[] }>;
  desligarDuasEtapas(senha: string): Promise<void>;
  aparelhos(): Promise<ListaDeAparelhos>;
  desconectar(id: number): Promise<void>;
  sairDosOutros(): Promise<void>;
  avisos(): Promise<{ resultados: AvisoDoPerfil[] }>;
  mudarAviso(grupo: never, ligado: boolean): Promise<{ resultados: AvisoDoPerfil[] }>;
  atividade(): Promise<AtividadeRecente>;
  notificacoes(f?: { nao_lidas?: boolean; pagina?: number }): Promise<ListaDeNotificacoes>;
  lerNotificacao(id: number): Promise<void>;
  lerTodasAsNotificacoes(): Promise<void>;
};

export type FontePerfil = {
  variante: "empresa" | "plataforma";
  /** No painel, o `eu` já vem adaptado para a forma `Eu` que a tela lê (ver `euDoPainelComoEu`). */
  eu: Eu;
  sair: () => Promise<void>;
  chaveDoEu: readonly string[];
  api: ApiDoPerfil;
  executar: <T>(acao: () => Promise<T>) => Promise<T>;
  textoDosAvisos: Record<string, { titulo: string; apoio: string }>;
  /** As opções de "Como devemos escrever", só no painel (a função é escrita nas duas formas). */
  rotulosDaFuncao?: { feminino: string; masculino: string };
  /** `dono`, `suporte`...: só no painel, para a dica da Função. */
  funcao?: string;
  /** Destino de "Ver tudo na auditoria". */
  rotaDaAuditoria: string;
  /** Um `link` do sino, já conferido, na forma que o roteador desta área entende. */
  rotaDoAviso: (caminho: string) => string;
  /** O que a página de Meu perfil escreve embaixo de "Aparência". */
  linkDaMarca: boolean;
};

const Contexto = createContext<FontePerfil | null>(null);

export function useFonte(): FontePerfil {
  const f = useContext(Contexto);
  if (!f) throw new Error("useFonte fora de uma FonteDaEmpresa ou FonteDoPainel");
  return f;
}

export function FonteDaEmpresa({ children }: { children: ReactNode }) {
  const { eu, sair } = useSessao();
  const { executar, dialogo } = useReconfirmar2fa();
  const valor = useMemo<FontePerfil>(
    () => ({ variante: "empresa", eu, sair, chaveDoEu: CHAVE_DA_EMPRESA, api: perfil as unknown as ApiDoPerfil, executar, textoDosAvisos: TEXTO_DOS_AVISOS, rotaDaAuditoria: "/admin/auditoria", rotaDoAviso: (c) => c, linkDaMarca: true }),
    [eu, sair, executar],
  );
  return (
    <Contexto.Provider value={valor}>
      {children}
      {dialogo}
    </Contexto.Provider>
  );
}

/** O `eu` do painel na forma `Eu` que a tela de perfil lê. Sem empresa, filial nem perfil de locadora: só o que a `PLT-22` mostra. */
export function euDoPainelComoEu(eu: EuDoPainel): Eu {
  return {
    ...eu,
    perfil: "administrador",
    filiais: [],
    suporte: null,
    apelido: "",
    como_chamar: eu.nome.split(/\s+/)[0] ?? "",
    rotulo_perfil: eu.rotulo_funcao,
    rotulo_filiais: "",
  } as unknown as Eu;
}

export function FonteDoPainel({ children }: { children: ReactNode }) {
  const { eu: euDoPainel, sair, executarComReconfirmacao } = useSessaoDoPainel();
  const painel = euDoPainel as EuDoPainel;
  const eu = useMemo(() => euDoPainelComoEu(painel), [painel]);
  const valor = useMemo<FontePerfil>(
    () => ({
      variante: "plataforma",
      eu,
      sair,
      chaveDoEu: CHAVE_DO_PAINEL,
      api: perfilPlataforma as unknown as ApiDoPerfil,
      executar: executarComReconfirmacao,
      textoDosAvisos: TEXTO_DOS_AVISOS_DO_PAINEL,
      rotulosDaFuncao: painel.rotulos_da_funcao,
      funcao: painel.funcao,
      rotaDaAuditoria: "/auditoria",
      rotaDoAviso: rotaDoPainel,
      linkDaMarca: false,
    }),
    [eu, painel, sair, executarComReconfirmacao],
  );
  // A janela de reconfirmar 2 etapas já fica na sessão do painel.
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}
