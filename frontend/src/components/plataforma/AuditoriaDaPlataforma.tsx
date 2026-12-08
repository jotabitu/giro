"use client";

import { useQuery } from "@tanstack/react-query";
import { SlidersHorizontal, X } from "lucide-react";
import { useState } from "react";
import {
  Button,
  Gaveta,
  Icone,
  KpiGrid,
  KpiTile,
  SegmentedControl,
  StatusBadge,
} from "@/design-system";
import { CampoSelecao } from "@/components/lista/CampoSelecao";
import { Paginacao } from "@/components/lista/Paginacao";
import {
  plataforma,
  type EventoDaPlataforma,
  type FiltroDaAuditoriaDaPlataforma,
} from "@/lib/api";
import { tomDoEvento } from "@/lib/auditoria";
import { mensagemDoErro } from "@/lib/erros";
import { useFiltrosNaUrl } from "@/lib/filtros-url";
import { dataHoraCurta } from "@/lib/formatos";
import {
  ABAS_DA_AUDITORIA,
  nomeDaEmpresa,
  PERIODOS_DA_AUDITORIA_PLATAFORMA,
  quandoFoi,
} from "@/lib/painel-plataforma";
import { SeletorDeEmpresa, SeletorDeEmpresaEmbutido } from "./SeletorDeEmpresa";

// Referência: docs/telas/html/Plat-Auditoria-Desktop.dc.html, -Mobile e Plat-Auditoria-Filtros-Mobile. Contrato: docs/api/plataforma.md, "Auditoria da plataforma · leva 1".
// Quem, o que e o detalhe são textos prontos da API (AUD-01, AUD-03). Sem "Exportar CSV" (AUD-07, fase 2) e sem o filtro "Pessoa" (leva 3).

type Aba = (typeof ABAS_DA_AUDITORIA)[number]["valor"];
type Periodo = (typeof PERIODOS_DA_AUDITORIA_PLATAFORMA)[number]["valor"];
const ABAS_DO_CELULAR = ABAS_DA_AUDITORIA.filter((a) =>
  ["tudo", "suporte", "financeiro", "seguranca"].includes(a.valor),
);

function Resumo({ e }: { e: EventoDaPlataforma }) {
  const tom = tomDoEvento(e);
  return tom ? (
    <StatusBadge tom={tom} compacto>
      {e.resumo}
    </StatusBadge>
  ) : (
    <span>{e.resumo}</span>
  );
}

function Quem({ e }: { e: EventoDaPlataforma }) {
  return (
    <span className="flex items-center gap-3">
      <span
        aria-hidden="true"
        className="grid size-9 shrink-0 place-items-center rounded-md bg-surface-sunken text-caption font-semibold"
      >
        {e.ator.iniciais}
      </span>
      <span>{e.ator.nome}</span>
    </span>
  );
}

const onde = (e: EventoDaPlataforma): string =>
  e.empresa ? nomeDaEmpresa(e.empresa) : (e.objeto?.codigo ?? "—");

/** Auditoria de acessos do painel (`Plat-Auditoria`): só o Dono, só leitura; ninguém apaga nem edita um registro. */
export function AuditoriaDaPlataforma() {
  const { valor, definir, paginacao } = useFiltrosNaUrl();
  const aba = (ABAS_DA_AUDITORIA.find((a) => a.valor === valor("categoria"))
    ?.valor ?? "tudo") as Aba;
  const periodo = (PERIODOS_DA_AUDITORIA_PLATAFORMA.find(
    (p) => p.valor === valor("periodo"),
  )?.valor ?? "7d") as Periodo;
  const empresaId = Number(valor("empresa")) || undefined;
  const cursor = valor("cursor") ?? undefined;
  const [filtrando, setFiltrando] = useState(false);

  const filtro: FiltroDaAuditoriaDaPlataforma = {
    categoria: aba === "tudo" ? undefined : aba,
    periodo,
    empresa: empresaId,
    cursor,
  };
  const consulta = useQuery({
    queryKey: ["plataforma", "auditoria", filtro],
    queryFn: () => plataforma.auditoria(filtro),
    placeholderData: (anterior) => anterior,
  });
  const empresa = useQuery({
    queryKey: ["plataforma", "empresa", empresaId],
    queryFn: () => plataforma.empresa(empresaId as number),
    enabled: empresaId !== undefined,
  });
  const d = consulta.data;
  const eventos = d?.resultados ?? [];
  const ind = d?.indicadores;
  const filtrado =
    aba !== "tudo" || periodo !== "7d" || empresaId !== undefined;
  const mudarAba = (v: string) =>
    definir({ categoria: v === "tudo" ? null : v });
  const mudarEmpresa = (id: number | null) =>
    definir({ empresa: id === null ? null : String(id) });
  const nomeDoFiltro =
    empresaId === undefined
      ? "todas"
      : empresa.data
        ? nomeDaEmpresa(empresa.data)
        : "…";
  const mudarPeriodo = (v: string) =>
    definir({ periodo: v === "7d" ? null : v });

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-title md:text-display">Auditoria de acessos</h1>
          <p className="mt-1.5 mb-0 hidden text-body text-ink-muted md:block">
            Tudo que a sua equipe fez no painel e nas contas dos clientes ·
            guardado por 5 anos
          </p>
        </div>
        <button
          type="button"
          aria-label="Filtrar"
          onClick={() => setFiltrando(true)}
          className="wl-icon-btn wl-icon-btn--sm size-11 md:hidden"
        >
          <Icone de={SlidersHorizontal} />
        </button>
      </header>

      {ind && (
        <KpiGrid>
          <KpiTile
            destaque
            rotulo="Acessos de suporte"
            valor={String(ind.acessos_suporte_30d)}
            contexto="nos últimos 30 dias"
          />
          <KpiTile
            rotulo="Com edição"
            valor={String(ind.acessos_suporte_com_edicao_30d)}
            contexto="nos últimos 30 dias"
          />
          <KpiTile
            rotulo="Logins bloqueados"
            valor={String(ind.logins_bloqueados_hoje)}
            contexto={quandoFoi(ind.ultimo_login_bloqueado_em)}
          />
          <KpiTile
            rotulo="Mudanças de preço"
            valor={String(ind.mudancas_de_preco_7d)}
            contexto={quandoFoi(ind.ultima_mudanca_de_preco_em)}
          />
        </KpiGrid>
      )}

      <section className="md:wl-panel flex flex-col gap-4" aria-label="Eventos">
        <div className="hidden flex-wrap items-center gap-3 md:flex">
          <SegmentedControl
            rotulo="Filtro"
            opcoes={ABAS_DA_AUDITORIA}
            valor={aba}
            aoMudar={mudarAba}
          />
          <div className="ml-auto flex flex-wrap items-center gap-2">
            <SeletorDeEmpresa
              empresaId={empresaId}
              rotulo={nomeDoFiltro}
              aoEscolher={mudarEmpresa}
            />
            <select
              aria-label="Período"
              value={periodo}
              onChange={(ev) => mudarPeriodo(ev.target.value)}
              className="wl-btn wl-btn--sm"
            >
              {PERIODOS_DA_AUDITORIA_PLATAFORMA.map((p) => (
                <option key={p.valor} value={p.valor}>
                  {p.rotulo}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="md:hidden">
          <div
            role="group"
            aria-label="Categoria"
            className="flex gap-2 overflow-x-auto pb-1"
          >
            {ABAS_DO_CELULAR.map((a) => (
              <button
                key={a.valor}
                type="button"
                aria-pressed={a.valor === aba}
                onClick={() => mudarAba(a.valor)}
                className={`inline-flex h-[44px] shrink-0 items-center rounded-pill px-4 text-body whitespace-nowrap ${a.valor === aba ? "bg-solid text-on-solid" : "bg-surface-sunken text-ink"}`}
              >
                {a.rotulo}
              </button>
            ))}
          </div>
        </div>

        {empresaId !== undefined && (
          <div className="flex md:hidden">
            <button
              type="button"
              onClick={() => definir({ empresa: null })}
              className="wl-btn wl-btn--sm"
              aria-label="Tirar o filtro de empresa"
            >
              Empresa: {empresa.data ? nomeDaEmpresa(empresa.data) : "…"}
              <Icone de={X} />
            </button>
          </div>
        )}

        {consulta.isError && (
          <p role="alert" className="text-body">
            {mensagemDoErro(consulta.error)}
          </p>
        )}
        {consulta.isPending && (
          <p className="text-body text-ink-muted" aria-busy="true">
            Carregando os eventos…
          </p>
        )}
        {d && eventos.length === 0 && (
          <p className="py-6 text-center text-body text-ink-muted">
            {filtrado
              ? "Nenhum evento com esses filtros. Tire um filtro ou aumente o período."
              : "Nenhum evento no período."}
          </p>
        )}

        {d && eventos.length > 0 && (
          <>
            <div className="hidden overflow-x-auto md:block">
              <table
                className="wl-table"
                aria-label="Eventos da auditoria da plataforma"
              >
                <thead>
                  <tr>
                    <th scope="col">Quando</th>
                    <th scope="col">Quem</th>
                    <th scope="col">O que</th>
                    <th scope="col">Onde</th>
                    <th scope="col">Detalhe</th>
                  </tr>
                </thead>
                <tbody>
                  {eventos.map((e) => (
                    <tr key={e.id}>
                      <td>
                        <span className="wl-mono whitespace-nowrap">
                          {dataHoraCurta(e.ocorrido_em)}
                        </span>
                      </td>
                      <td>
                        <Quem e={e} />
                      </td>
                      <td>
                        <Resumo e={e} />
                      </td>
                      <td>{onde(e)}</td>
                      <td>
                        <span className="wl-cell-sub">{e.detalhe}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <ul className="m-0 list-none rounded-lg bg-surface px-4 py-2 md:hidden">
              {eventos.map((e) => (
                <li
                  key={e.id}
                  className="flex flex-col gap-1 border-b border-line py-[14px] last:border-b-0"
                >
                  <span>
                    <Resumo e={e} />
                  </span>
                  <span className="text-caption text-ink-muted">
                    {e.detalhe}
                  </span>
                  <span className="wl-mono text-caption text-ink-muted">
                    {e.ator.nome} · {onde(e)} · {dataHoraCurta(e.ocorrido_em)}
                  </span>
                </li>
              ))}
            </ul>
            <Paginacao
              texto={`Mostrando ${eventos.length}`}
              anterior={d.anterior}
              proximo={d.proximo}
              {...paginacao}
            />
          </>
        )}
      </section>

      <p className="m-0 text-caption text-ink-muted">
        Os registros não podem ser apagados nem editados, nem pelo dono. Cada
        empresa também vê, na auditoria dela, quando alguém da sua equipe
        entrou.
      </p>

      {filtrando && (
        <Gaveta
          aberto
          aoFechar={() => setFiltrando(false)}
          titulo="Filtros"
          lado="baixo"
          acoes={
            <Button variante="solido" onClick={() => setFiltrando(false)}>
              Ver os eventos
            </Button>
          }
        >
          <div className="flex flex-col gap-4">
            <CampoSelecao
              rotulo="Categoria"
              value={aba}
              onChange={(ev) => mudarAba(ev.target.value)}
              opcoes={ABAS_DA_AUDITORIA.map((a) => ({
                valor: a.valor,
                rotulo: a.rotulo,
              }))}
            />
            <SeletorDeEmpresaEmbutido
              empresaId={empresaId}
              aoEscolher={mudarEmpresa}
            />
            <CampoSelecao
              rotulo="Período"
              value={periodo}
              onChange={(ev) => mudarPeriodo(ev.target.value)}
              opcoes={PERIODOS_DA_AUDITORIA_PLATAFORMA.map((p) => ({
                valor: p.valor,
                rotulo: p.rotulo,
              }))}
            />
          </div>
        </Gaveta>
      )}
    </div>
  );
}
