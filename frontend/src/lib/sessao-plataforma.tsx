"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, type ReactNode } from "react";
import { useReconfirmar2fa } from "@/components/acesso/useReconfirmar2fa";
import { ErroApi, plataforma, type EuPlataforma } from "@/lib/api";
import { accessDoPainel, aoPerderSessaoDoPainel } from "@/lib/api/http-painel";
import { useEmUso } from "@/lib/atividade";
import { loginComProximo } from "@/lib/host-plataforma";

// Sessão do painel (docs/api/plataforma.md, "Host, login e sessão"). Separada da sessão da empresa (lib/sessao.tsx).
export const CHAVE_DO_EU = ["plataforma", "eu"] as const;
export const CHAVE_DOS_CONTADORES = ["plataforma", "contadores"] as const;
const VALIDADE = 5 * 60_000;
const INTERVALO_DOS_CONTADORES = 60_000;

/** Sem access na memória (página aberta ou recarregada), renova pelo cookie antes de ler o `eu`. Com access vencido, o cliente renova no 401. */
async function buscarEu(): Promise<EuPlataforma> {
  if (!accessDoPainel()) await plataforma.renovar();
  return plataforma.eu();
}

type Sessao = {
  eu: EuPlataforma;
  sair: () => Promise<void>;
  /**
   * Roda uma ação que pede 2 etapas recentes (403 `2fa_recente`, ADR 0046, item 5): no 403, abre o diálogo, reconfirma e repete a ação
   * uma vez, sem recarregar a tela. Cancelar o diálogo rejeita com `ReconfirmacaoCancelada`.
   */
  executarComReconfirmacao: <T>(acao: () => Promise<T>) => Promise<T>;
};
const Contexto = createContext<Sessao | null>(null);

export function SessaoDoPainelProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const rota = usePathname();
  const cliente = useQueryClient();
  const { executar, dialogo } = useReconfirmar2fa((c) => plataforma.reconfirmar2fa(c));

  const consulta = useQuery({ queryKey: CHAVE_DO_EU, queryFn: buscarEu, staleTime: VALIDADE });

  const paraOLogin = useCallback(() => {
    cliente.clear();
    // O endereço inteiro, com a consulta: a pessoa volta para onde estava (o ?proximo= é conferido no login).
    router.replace(loginComProximo(window.location.pathname + window.location.search));
  }, [cliente, router]);

  const sair = useCallback(async () => {
    // Sem rede o POST falha, mas a pessoa pediu para sair: a tela sai do mesmo jeito.
    await plataforma.sair().catch(() => undefined);
    await cliente.cancelQueries();
    cliente.clear();
    router.replace("/plataforma/entrar");
  }, [cliente, router]);

  // Sessão que acaba no meio do uso (renovação recusada, 401 `sessao_encerrada`): volta ao login.
  useEffect(() => aoPerderSessaoDoPainel(paraOLogin), [paraOLogin]);

  const semSessao = consulta.error instanceof ErroApi && consulta.error.status === 401;
  useEffect(() => {
    if (semSessao) paraOLogin();
  }, [semSessao, paraOLogin, rota]);

  const valor = useMemo(() => (consulta.data ? { eu: consulta.data, sair, executarComReconfirmacao: executar } : null), [consulta.data, sair, executar]);

  if (consulta.isError && !semSessao) {
    return (
      <main className="grid min-h-screen place-items-center p-6">
        <p role="alert" className="text-body text-ink-muted">
          Não foi possível carregar sua conta. Atualize a página.
        </p>
      </main>
    );
  }
  if (!valor) {
    return (
      <main className="grid min-h-screen place-items-center p-6" aria-busy="true">
        <p className="text-body text-ink-muted">Carregando…</p>
      </main>
    );
  }
  return (
    <Contexto.Provider value={valor}>
      {children}
      {dialogo}
    </Contexto.Provider>
  );
}

export function useSessaoDoPainel(): Sessao {
  const v = useContext(Contexto);
  if (!v) throw new Error("useSessaoDoPainel fora do SessaoDoPainelProvider");
  return v;
}

/** Números do menu, de 60 em 60 segundos enquanto a pessoa usa a tela. Parado, não chama a API e não segura a sessão. */
export function useContadoresDoPainel(): Partial<Record<string, number>> {
  const emUso = useEmUso();
  const { data } = useQuery({
    queryKey: CHAVE_DOS_CONTADORES,
    queryFn: async () => (await plataforma.contadores()).contadores,
    staleTime: INTERVALO_DOS_CONTADORES,
    refetchInterval: emUso ? INTERVALO_DOS_CONTADORES : false,
    // O menu funciona sem os números: falha do contador não derruba a tela (a API da leva 1-B pode chegar depois).
    retry: false,
  });
  return data ?? {};
}
