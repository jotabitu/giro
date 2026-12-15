"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, SelectField } from "@/design-system";
import { importacao, ErroApi, type Importacao } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";

const NAO_IMPORTAR = "__nao__";
const PRIMEIRAS = 4;

/** IMP-10: "NOME → Nome", "9 de 10 colunas reconhecidas" e o "Ajustar". Tudo vem de `colunas` da API. */
export function ColunasDaPlanilha({ imp, podeAjustar }: { imp: Importacao; podeAjustar: boolean }) {
  const cliente = useQueryClient();
  const colunas = imp.colunas;
  const [ajustando, setAjustando] = useState(false);
  const [verTodas, setVerTodas] = useState(false);
  const [escolhas, setEscolhas] = useState<Record<number, string>>({});
  const ajustar = useMutation({
    mutationFn: () => {
      const mudancas = Object.entries(escolhas).map(([indice, v]) => ({ indice: Number(indice), campo: v === NAO_IMPORTAR ? null : v }));
      return importacao.ajustarColunas(imp.id, mudancas);
    },
    onSuccess: async () => {
      setAjustando(false);
      setEscolhas({});
      await cliente.invalidateQueries({ queryKey: ["importacao"] });
    },
  });
  if (!colunas) return null;

  const reconhecidas = colunas.ligacoes.filter((l) => l.campo !== null);
  const fora = colunas.ligacoes.filter((l) => l.campo === null).map((l) => l.cabecalho);
  const frase = [
    `${colunas.reconhecidas} de ${colunas.total} colunas reconhecidas`,
    colunas.para_observacoes.length > 0 ? `${colunas.para_observacoes.map((n) => `“${n}”`).join(", ")} ${colunas.para_observacoes.length === 1 ? "vai" : "vão"} para Observações` : null,
    fora.length > 0 ? `${fora.map((n) => `“${n}”`).join(" e ")} ${fora.length === 1 ? "fica" : "ficam"} de fora` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  const erroDasLigacoes = ajustar.error instanceof ErroApi ? ajustar.error.campos?.ligacoes : undefined;
  const valorDe = (indice: number, campo: string | null) => escolhas[indice] ?? campo ?? NAO_IMPORTAR;

  // No celular a tabela some (a referência só diz "colunas reconhecidas"); a frase fica quando há algo a avisar ou ajustar.
  const tudoCerto = colunas.reconhecidas === colunas.total && colunas.para_observacoes.length === 0 && colunas.parecem_documento.length === 0 && colunas.problemas.length === 0;
  const aparecem = verTodas ? reconhecidas : reconhecidas.slice(0, PRIMEIRAS);

  return (
    <div className="flex flex-col gap-3">
      <div className="hidden text-caption text-ink-muted md:block">Colunas reconhecidas</div>
      <table className="hidden w-full border-collapse overflow-hidden rounded-md bg-surface text-caption md:table">
        <tbody>
          {aparecem.map((l) => (
            <tr key={l.indice} className="border-b border-line last:border-b-0">
              <td className="wl-mono px-3 py-2">{l.cabecalho}</td>
              <td className="w-6 text-center text-ink-muted" aria-hidden="true">
                →
              </td>
              <td className="px-3 py-2">{l.rotulo}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {reconhecidas.length > PRIMEIRAS && (
        <button type="button" className="hidden self-start text-caption underline md:block" aria-expanded={verTodas} onClick={() => setVerTodas((x) => !x)}>
          {verTodas ? "Ver só as primeiras" : `Ver todas (${reconhecidas.length})`}
        </button>
      )}
      <p className={`m-0 text-caption text-ink-muted ${tudoCerto ? "hidden md:block" : ""}`}>
        {frase}
        {colunas.pode_ajustar && podeAjustar && (
          <>
            {" · "}
            <button type="button" className="min-h-[44px] underline md:min-h-0" onClick={() => setAjustando((x) => !x)}>
              Ajustar
            </button>
          </>
        )}
      </p>
      {colunas.parecem_documento.length > 0 && (
        <p role="note" className="m-0 text-caption text-ink-muted">
          {colunas.parecem_documento.map((n) => `“${n}”`).join(", ")} {colunas.parecem_documento.length === 1 ? "parece documento e não vai" : "parecem documento e não vão"} para Observações. Use “Ajustar” se quiser mandar.
        </p>
      )}
      {colunas.problemas.map((p) => (
        <p key={p} role="alert" className="m-0 rounded-md bg-critical-soft p-3 text-caption text-critical-ink">
          {p}
        </p>
      ))}

      {ajustando && (
        <fieldset className="m-0 flex flex-col gap-3 rounded-md bg-surface p-3">
          <legend className="sr-only">Ajustar as colunas</legend>
          {colunas.ligacoes.map((l) => (
            <SelectField
              key={l.indice}
              cheio
              rotulo={`Coluna “${l.cabecalho}”`}
              opcoes={[{ valor: NAO_IMPORTAR, rotulo: "Não importar" }, ...colunas.opcoes.map((o) => ({ valor: o.campo, rotulo: o.rotulo + (o.obrigatoria ? " *" : "") }))]}
              value={valorDe(l.indice, l.campo)}
              onChange={(e) => setEscolhas((x) => ({ ...x, [l.indice]: e.target.value }))}
            />
          ))}
          {erroDasLigacoes && (
            <p role="alert" className="m-0 text-caption text-critical-ink">
              {erroDasLigacoes}
            </p>
          )}
          {ajustar.isError && !erroDasLigacoes && (
            <p role="alert" className="m-0 text-caption text-critical-ink">
              {mensagemDoErro(ajustar.error)}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Button compacto variante="solido" disabled={ajustar.isPending || Object.keys(escolhas).length === 0} onClick={() => ajustar.mutate()}>
              {ajustar.isPending ? "Conferindo…" : "Conferir de novo"}
            </Button>
            <Button
              compacto
              variante="quieto"
              onClick={() => {
                setAjustando(false);
                setEscolhas({});
                ajustar.reset();
              }}
            >
              Cancelar
            </Button>
          </div>
        </fieldset>
      )}
    </div>
  );
}
