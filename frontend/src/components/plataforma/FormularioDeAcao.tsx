"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, type FormEvent, type ReactNode } from "react";
import { Button } from "@/design-system";
import { plataforma, type AcoesDaEmpresa, type DetalheDaEmpresaL2 } from "@/lib/api";
import { guardarAvisoDoDetalhe } from "@/lib/aviso-do-detalhe";
import { mensagemDoErro } from "@/lib/erros";
import { ReconfirmacaoCancelada } from "@/lib/reconfirmar-2fa";
import { CHAVE_DOS_CONTADORES } from "@/lib/sessao-plataforma";

// Moldura das páginas de ação sobre a empresa (leva 2): o formulário em diálogo, no mesmo desenho do "Entrar como suporte".
// A tela só mostra o que a API manda: a ação só abre com `acoes.<chave>` verdadeira, e o erro de cada recusa vem com a `mensagem` dela.

export const chaveDaEmpresa = (id: number) => ["plataforma", "empresa", id] as const;

/**
 * Lê o detalhe da empresa e confere a ação. Sem `acoes.<chave>`, a página volta ao detalhe (contrato). `concluir` grava o detalhe novo
 * no cache, guarda a frase de sucesso e leva ao detalhe.
 */
export function useEmpresaDaAcao(id: number, acao: keyof AcoesDaEmpresa) {
  const router = useRouter();
  const cliente = useQueryClient();
  const consulta = useQuery({ queryKey: chaveDaEmpresa(id), queryFn: () => plataforma.empresa(id) });
  const e = consulta.data as DetalheDaEmpresaL2 | undefined;
  const semAcao = e !== undefined && !e.acoes[acao];
  const terminou = useRef(false);

  useEffect(() => {
    if (semAcao && !terminou.current) router.replace(`/empresas/${id}`);
  }, [semAcao, id, router]);

  function concluir(nova: DetalheDaEmpresaL2, frase: string) {
    terminou.current = true;
    cliente.setQueryData(chaveDaEmpresa(id), nova);
    void cliente.invalidateQueries({ queryKey: ["plataforma", "empresas"] });
    void cliente.invalidateQueries({ queryKey: CHAVE_DOS_CONTADORES });
    guardarAvisoDoDetalhe(frase);
    router.push(`/empresas/${id}`);
  }

  return { consulta, empresa: semAcao ? undefined : e, concluir };
}

/** Carregando e erro da leitura que abre a página; `null` quando já dá para mostrar o formulário. */
export function EstadoDaPagina({ erro, voltar, carregando = "Carregando a empresa…" }: { erro?: unknown; voltar: string; carregando?: string }) {
  if (erro) {
    return (
      <div className="mx-auto flex w-full max-w-[560px] flex-col gap-4">
        <p role="alert" className="rounded-lg bg-critical-soft p-4 text-body text-critical-ink">
          {mensagemDoErro(erro)}
        </p>
        <Link href={voltar} className="wl-btn self-start">
          Voltar à empresa
        </Link>
      </div>
    );
  }
  return (
    <p className="text-body text-ink-muted" aria-busy="true">
      {carregando}
    </p>
  );
}

export function FormularioDeAcao({
  titulo,
  apoio,
  voltar,
  rotuloDoBotao,
  critico = false,
  pronto,
  enviando,
  erro,
  aoEnviar,
  children,
}: {
  titulo: string;
  apoio: string;
  voltar: string;
  rotuloDoBotao: string;
  /** Confirmação de ação destrutiva (suspender): o botão principal sai na variante crítica. */
  critico?: boolean;
  pronto: boolean;
  enviando: boolean;
  erro?: unknown;
  aoEnviar: () => void;
  children: ReactNode;
}) {
  function enviar(ev: FormEvent) {
    ev.preventDefault();
    if (pronto && !enviando) aoEnviar();
  }
  return (
    <div className="mx-auto w-full max-w-[560px]">
      <form role="dialog" aria-label={titulo} className="wl-panel flex flex-col gap-5" onSubmit={enviar}>
        <div>
          <h1 className="text-title">{titulo}</h1>
          <p className="mt-1 mb-0 text-caption text-ink-muted">{apoio}</p>
        </div>
        {children}
        {erro !== undefined && erro !== null && !(erro instanceof ReconfirmacaoCancelada) && (
          <p role="alert" className="m-0 text-body text-critical-ink">
            {typeof erro === "string" ? erro : mensagemDoErro(erro)}
          </p>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Link href={voltar} className="wl-btn">
            Cancelar
          </Link>
          <Button type="submit" variante={critico ? "critico" : "solido"} disabled={!pronto || enviando}>
            {enviando ? "Enviando…" : rotuloDoBotao}
          </Button>
        </div>
      </form>
    </div>
  );
}

/** Texto de apoio em caixa (as "notas" das telas de referência). */
export function Nota({ children, critica = false }: { children: ReactNode; critica?: boolean }) {
  return <p className={`m-0 rounded-lg p-4 text-caption ${critica ? "bg-critical-soft text-critical-ink" : "bg-surface-sunken text-ink-muted"}`}>{children}</p>;
}

/** Erro de campo que a API devolve em 400 `validacao` (`campos`). */
export const erroDoCampo = (erro: unknown, campo: string): string | undefined => (erro && typeof erro === "object" && "campos" in erro ? (erro as { campos?: Record<string, string> }).campos?.[campo] : undefined);
