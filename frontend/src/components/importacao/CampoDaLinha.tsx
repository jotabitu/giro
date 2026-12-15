"use client";

import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { importacao, type Importacao, type LinhaDaImportacao } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";

/** IMP-11: a API aceita corrigir linha `pronta`, `com_erro` e `ja_cadastrado` (importação `validada` ou `concluida`). */
export const linhaEditavel = (l: Pick<LinhaDaImportacao, "status">): boolean => l.status === "pronta" || l.status === "com_erro" || l.status === "ja_cadastrado";

/** Troca a linha devolvida pela API em todas as listas de linhas já em cache, sem refazer a consulta: a tabela não pisca e o foco fica onde está. */
export function guardarLinha(cliente: QueryClient, importacaoId: number, nova: LinhaDaImportacao): void {
  cliente.setQueriesData<LinhaDaImportacao[]>({ queryKey: ["importacao", "linhas", importacaoId] }, (lista) => (Array.isArray(lista) ? lista.map((x) => (x.numero === nova.numero ? nova : x)) : lista));
}

const CLASSES = {
  celula: "wl-input wl-mono !h-[34px] !px-2.5 !text-[14px] max-md:!h-[44px] max-md:!w-full",
  painel: "wl-input !h-[40px] !w-full !px-3 !text-[14px] max-md:!h-[44px]",
} as const;

/**
 * Campo de uma linha da conferência (IMP-11). Guarda o texto localmente: digitar não mexe no resto da tela, o campo não perde o foco nem o cursor.
 * Só envia à API ao sair do campo ou no Enter. A resposta troca só aquela linha no cache; contagens e resumo da importação são recarregados em segundo plano.
 */
export function CampoDaLinha({ imp, linha, campo, variante = "celula", largura, rotulo }: { imp: Importacao; linha: LinhaDaImportacao; campo: string; variante?: keyof typeof CLASSES; largura?: number; rotulo: string }) {
  const cliente = useQueryClient();
  const doServidor = linha.dados[campo] ?? "";
  const [valor, setValor] = useState(doServidor);
  /** O que a API já tem (ou está recebendo) para este campo. */
  const enviado = useRef(doServidor);
  const focado = useRef(false);
  const comErro = linha.status === "com_erro" && linha.erros.some((e) => e.campo === campo);

  // Mudança que veio de fora (a API normalizou o texto, outra edição): só entra quando a pessoa não está digitando aqui.
  useEffect(() => {
    if (!focado.current && doServidor !== enviado.current) {
      enviado.current = doServidor;
      setValor(doServidor);
    }
  }, [doServidor]);

  const corrigir = useMutation({
    mutationFn: (v: string) => importacao.corrigir(imp.id, linha.numero, { [campo]: v }),
    onSuccess: async (nova) => {
      guardarLinha(cliente, imp.id, nova);
      await cliente.invalidateQueries({ queryKey: ["importacao"], predicate: (q) => q.queryKey[1] !== "linhas" });
    },
    onError: () => {
      enviado.current = doServidor;
    },
  });

  function enviar() {
    const v = valor.trim();
    if (v === enviado.current.trim()) return;
    enviado.current = v;
    corrigir.mutate(v);
  }

  return (
    <>
      <input
        className={`${CLASSES[variante]} ${comErro ? "!border-critical" : ""}`}
        style={largura && variante === "celula" ? { width: largura } : undefined}
        aria-label={rotulo}
        aria-invalid={comErro || undefined}
        aria-busy={corrigir.isPending || undefined}
        value={valor}
        onChange={(e) => setValor(e.target.value)}
        onFocus={() => {
          focado.current = true;
        }}
        onBlur={() => {
          focado.current = false;
          enviar();
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            enviar();
          }
        }}
      />
      {corrigir.isError && (
        <span role="alert" className="mt-1 block text-caption text-critical-ink">
          {mensagemDoErro(corrigir.error)}
        </span>
      )}
    </>
  );
}
