"use client";

import type { UseQueryResult } from "@tanstack/react-query";
import type { CSSProperties } from "react";
import { Button, KpiGrid, KpiTile, ProgressBar } from "@/design-system";
import type { ResumoDeVendas } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dinheiroSemZeros } from "@/lib/formatos";

/** "5 vendas · 94% da meta de R$ 50.000"; sem meta, o texto da API ("Sem meta em outubro."). */
function textoDoVendido({ vendido, meta }: ResumoDeVendas): string {
  const quantas = vendido.vazio ?? `${vendido.quantidade} ${vendido.quantidade === 1 ? "venda" : "vendas"}`;
  const daMeta = meta.valor_centavos == null || meta.pct == null ? meta.texto : `${meta.pct}% da meta de ${dinheiroSemZeros(meta.valor_centavos)}`;
  return `${quantas.replace(/\.$/, "")} · ${daMeta}`;
}

/** A barra da meta sobre o cartão escuro: preenchimento na cor da marca e trilho claro, pelas variáveis que ela lê. */
const BARRA_NO_ESCURO = { "--solid": "var(--brand)", "--surface-sunken": "color-mix(in srgb, var(--on-solid) 15%, transparent)" } as CSSProperties;

function Funil({ r, mes }: { r: ResumoDeVendas; mes: string }) {
  const etapas = [
    { rotulo: "Interessados", n: r.funil.interessados, classe: "" },
    { rotulo: "Proposta", n: r.funil.proposta, classe: "" },
    { rotulo: "Negociação", n: r.funil.negociacao, classe: "wl-pipe__col--brand" },
    { rotulo: "Vendido", n: r.funil.vendido, classe: "wl-pipe__col--solid" },
  ];
  return (
    <section className="wl-panel hidden md:block" aria-label={`Funil de ${mes}`}>
      <div className="wl-pipe">
        <div className="wl-pipe__head">
          <h2 className="wl-pipe__title m-0 text-body">Funil de {mes}</h2>
          {r.conversao.pct != null && <span className="wl-pipe__note">conversão de {r.conversao.pct}% em 30 dias</span>}
        </div>
        <div className="wl-pipe__row">
          {etapas.map((e) => (
            // A largura acompanha o número da etapa; é só desenho, o número escrito é o da API.
            <div key={e.rotulo} className={`wl-pipe__col ${e.classe}`} style={{ flex: e.n, minWidth: "max-content" }}>
              <div className="wl-pipe__bar" />
              <div className="wl-pipe__num">{e.n}</div>
              <div className="wl-pipe__label">{e.rotulo}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/**
 * Os números do topo e o funil do mês (VEN-08, VEN-09, VEN-12, VEN-19), todos de `GET /api/vendas/resumo/`.
 * No celular a referência mostra só o cartão do vendido, com a barra da meta e "Definir metas".
 * `aoDefinirMetas` só vem para quem define a meta (gerente e administrador).
 */
export function NumerosDeVendas({ consulta, mes, aoDefinirMetas }: { consulta: UseQueryResult<ResumoDeVendas>; mes: string; aoDefinirMetas?: () => void }) {
  if (consulta.isPending)
    return (
      <p className="text-body text-ink-muted" aria-busy="true">
        Carregando os números…
      </p>
    );
  if (consulta.isError)
    return (
      <p role="alert" className="text-body">
        {mensagemDoErro(consulta.error)}
      </p>
    );
  const r = consulta.data;
  const semMeta = r.meta.valor_centavos == null;
  const abertas = r.em_negociacao.quantidade;
  const vendido = { rotulo: `Vendido em ${mes}`, valor: dinheiroSemZeros(r.vendido.soma_centavos) };
  return (
    <>
      <div className="md:hidden">
        <KpiTile
          destaque
          {...vendido}
          contexto={
            <span className="flex w-full flex-col items-start gap-2">
              {r.meta.pct != null && (
                <span className="block w-full" style={BARRA_NO_ESCURO}>
                  <ProgressBar valor={r.meta.pct} rotulo={`Meta de ${mes}`} />
                </span>
              )}
              <span>{textoDoVendido(r)}</span>
              {aoDefinirMetas && (
                <Button variante="marca" compacto onClick={aoDefinirMetas}>
                  Definir metas
                </Button>
              )}
            </span>
          }
        />
      </div>
      <div className="hidden md:block">
        <KpiGrid>
          <KpiTile
            destaque
            {...vendido}
            contexto={
              <span className="flex flex-col items-start gap-2.5">
                <span>{textoDoVendido(r)}</span>
                {semMeta && aoDefinirMetas && (
                  <Button variante="marca" compacto onClick={aoDefinirMetas}>
                    Definir metas
                  </Button>
                )}
              </span>
            }
          />
          <KpiTile rotulo="Em negociação" valor={dinheiroSemZeros(r.em_negociacao.soma_centavos)} contexto={`${abertas} ${abertas === 1 ? "proposta aberta" : "propostas abertas"}`} />
          {/* A linha "desconto acima de N%" entra quando o resumo trouxer o limite da empresa. */}
          <KpiTile rotulo="Aguardando aprovação" valor={String(r.em_negociacao.aguardando_aprovacao)} />
          <KpiTile rotulo="Veículos à venda" valor={String(r.a_venda)} contexto="saíram da frota de locação" />
        </KpiGrid>
      </div>
      <Funil r={r} mes={mes} />
    </>
  );
}
