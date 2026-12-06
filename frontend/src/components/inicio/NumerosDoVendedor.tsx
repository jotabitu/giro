"use client";

import { useQuery } from "@tanstack/react-query";
import type { CSSProperties } from "react";
import { KpiGrid, KpiTile, Panel, ProgressBar } from "@/design-system";
import { vendas, type ResumoDeVendas } from "@/lib/api";
import { useAmbiente } from "@/lib/ambiente";
import { dinheiroSemZeros } from "@/lib/formatos";
import { mesDoDia, mesPorExtenso } from "@/lib/vendas";

// Referência: docs/telas/html/Vendedor-Desktop.dc.html e Vendedor-Mobile.dc.html (T-503, VEN-08, VEN-09, VEN-12, FIN-09).
// Meta, vendas do mês, comissão e funil vêm de `GET /api/vendas/resumo/`, que para o vendedor traz só os números dele (USR-08).

/** A barra da meta sobre o cartão escuro: preenchimento na cor da marca e trilho claro. */
const BARRA_NO_ESCURO = { "--solid": "var(--brand)", "--surface-sunken": "color-mix(in srgb, var(--on-solid) 15%, transparent)" } as CSSProperties;

export function useResumoDoVendedor() {
  const hoje = useAmbiente()?.hoje ?? new Date().toISOString().slice(0, 10);
  const consulta = useQuery({ queryKey: ["vendas", "resumo", mesDoDia(hoje)], queryFn: () => vendas.resumo(mesDoDia(hoje)), retry: false });
  return { ...consulta, mes: mesPorExtenso(hoje) };
}

function Funil({ r, mes }: { r: ResumoDeVendas; mes: string }) {
  const etapas = [
    { rotulo: "Interessados", n: r.funil.interessados },
    { rotulo: "Proposta", n: r.funil.proposta },
    { rotulo: "Negociação", n: r.funil.negociacao },
    { rotulo: "Vendido", n: r.funil.vendido },
  ];
  return (
    <Panel titulo="Meu funil" subtitulo={r.conversao.pct != null ? `conversão de ${r.conversao.pct}% em 30 dias` : `em ${mes}`}>
      <dl className="m-0 grid grid-cols-2 gap-4 md:grid-cols-4">
        {etapas.map((e) => (
          <div key={e.rotulo}>
            <dd className="m-0 text-title wl-mono">{e.n}</dd>
            <dt className="text-caption text-ink-muted">{e.rotulo}</dt>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

/** Os cartões do início do vendedor. Sem o recurso de vendas no plano (403) ou com erro, o bloco não aparece. */
export function NumerosDoVendedor() {
  const { data: r, mes } = useResumoDoVendedor();
  if (!r) return null;
  const v = r.vendido;
  const anterior = v.mes_anterior.quantidade;
  return (
    <>
      <KpiGrid>
        <KpiTile
          destaque
          rotulo={`Meta de ${mes}`}
          valor={dinheiroSemZeros(r.meta.vendido_centavos)}
          contexto={
            <span className="flex w-full flex-col items-start gap-2">
              {r.meta.pct != null && (
                <span className="block w-full" style={BARRA_NO_ESCURO}>
                  <ProgressBar valor={r.meta.pct} rotulo={`Meta de ${mes}`} />
                </span>
              )}
              <span>{r.meta.texto}</span>
            </span>
          }
        />
        <KpiTile rotulo="Vendas no mês" valor={String(v.quantidade)} contexto={v.vazio ?? `${anterior} no mês anterior`} />
        {/* FIN-09, FIN-10 (T-503): valor e "paga em 05 nov" vêm da API (`comissao_prevista`); sem ela, a comissão do mês. */}
        <KpiTile rotulo="Comissão prevista" valor={dinheiroSemZeros(r.comissao_prevista?.valor_centavos ?? v.comissao_centavos)} contexto={r.comissao_prevista?.texto ?? `vendas de ${mes}`} />
      </KpiGrid>
      <div className="hidden md:block">
        <Funil r={r} mes={mes} />
      </div>
    </>
  );
}
