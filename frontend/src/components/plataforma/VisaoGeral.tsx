"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  DataTable,
  KpiGrid,
  KpiTile,
  Panel,
  SearchField,
  SegmentedControl,
} from "@/design-system";
import {
  plataforma,
  type CartaoPrecisamDeVoce,
  type VisaoGeralPlataforma,
} from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dinheiro } from "@/lib/formatos";
import {
  hrefDoCartao,
  mesPorExtenso,
  taxaDeCancelamento,
  TOM_DO_CARTAO,
} from "@/lib/painel-plataforma";
import { COLUNAS_RESUMIDAS } from "./colunasDeEmpresas";

// Referência: docs/telas/html/Plataforma-Desktop.dc.html e Plataforma-Mobile.dc.html. Contrato: docs/api/plataforma.md, "GET visao-geral/".
// Todo número e todo texto vêm da API (PLT-10, IMP-05): a tela não soma, não conta e não decide quem precisa de atenção.

type Aba = "todas" | "em_teste" | "com_problema";
const ABAS: { valor: Aba; rotulo: string }[] = [
  { valor: "todas", rotulo: "Todas" },
  { valor: "em_teste", rotulo: "Em teste" },
  { valor: "com_problema", rotulo: "Com problema" },
];
const LINHAS_DA_LISTA = 4;

function Indicadores({ v }: { v: VisaoGeralPlataforma }) {
  const {
    receita_recorrente: receita,
    em_teste: teste,
    inadimplentes,
    cancelamentos,
  } = v;
  // Sem cobranca_e_faturas a API manda receita, inadimplentes e cancelamentos como null (PLT-09, PLT-10): o cartão não aparece.
  return (
    <KpiGrid autoajuste>
      {receita && (
        <KpiTile
          destaque
          rotulo="Receita recorrente"
          valor={dinheiro(receita.valor_centavos)}
          contexto={`${receita.empresas_pagantes} ${receita.empresas_pagantes === 1 ? "empresa pagante" : "empresas pagantes"}`}
        />
      )}
      <KpiTile
        rotulo="Em teste grátis"
        valor={String(teste.empresas)}
        contexto={`${teste.com_primeira_locacao} já ${teste.com_primeira_locacao === 1 ? "fez" : "fizeram"} a 1ª locação`}
      />
      {inadimplentes && (
        <KpiTile
          rotulo="Inadimplentes"
          valor={String(inadimplentes.empresas)}
        />
      )}
      {cancelamentos && (
        <KpiTile
          rotulo="Cancelamentos"
          valor={String(cancelamentos.no_mes)}
          contexto={`no mês · ${taxaDeCancelamento(cancelamentos.taxa_percentual)}`}
        />
      )}
    </KpiGrid>
  );
}

/** O funil de IMP-05: cada coluna é a etapa e o número de empresas em teste que já passaram por ela; a última, a 1ª locação, em solid. */
function Funil({ v }: { v: VisaoGeralPlataforma["funil"] }) {
  return (
    <div className="wl-pipe mt-3">
      <div className="wl-pipe__head">
        <span className="wl-pipe__title">
          Implantação{" "}
          {v.empresas === 1 ? "da empresa" : `das ${v.empresas} empresas`} em
          teste
        </span>
        <span className="wl-pipe__note">onde cada uma parou</span>
      </div>
      <ol className="wl-pipe__row m-0 list-none p-0">
        {v.etapas.map((e, i) => (
          <li
            key={e.etapa}
            className={`wl-pipe__col ${i === v.etapas.length - 1 ? "wl-pipe__col--solid" : ""}`}
            style={{ flex: Math.max(e.empresas, 0.5) }}
          >
            <div className="wl-pipe__bar" aria-hidden="true" />
            <div className="wl-pipe__num">{e.empresas}</div>
            <div className="wl-pipe__label">{e.rotulo}</div>
          </li>
        ))}
      </ol>
    </div>
  );
}

function Cartao({ c }: { c: CartaoPrecisamDeVoce }) {
  const tom =
    TOM_DO_CARTAO[c.codigo] === "critico"
      ? "bg-critical-soft text-critical-ink"
      : "bg-warning-soft text-warning-ink";
  return (
    <Link
      href={hrefDoCartao(c.codigo)}
      className="flex items-center gap-3 rounded-lg bg-surface-sunken p-3 text-ink no-underline"
    >
      <span
        className={`grid size-9 shrink-0 place-items-center rounded-full text-body font-semibold ${tom}`}
      >
        {c.empresas}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-body font-medium">{c.rotulo}</span>
        {c.detalhe && (
          <span className="block text-caption text-ink-muted">{c.detalhe}</span>
        )}
      </span>
    </Link>
  );
}

function ListaDaVisaoGeral() {
  const [aba, setAba] = useState<Aba>("todas");
  const consulta = useQuery({
    queryKey: ["plataforma", "empresas", "visao-geral", aba],
    queryFn: () =>
      plataforma.empresas({
        situacao: aba === "todas" ? undefined : aba,
        ordem: "-ultimo_acesso_em",
      }),
  });
  const linhas = (consulta.data?.resultados ?? []).slice(0, LINHAS_DA_LISTA);
  return (
    <Panel
      titulo={
        <Link href="/plataforma/empresas" className="text-inherit no-underline">
          Empresas
        </Link>
      }
      acao={
        <div className="max-w-full overflow-x-auto [&_button]:whitespace-nowrap">
          <SegmentedControl
            rotulo="Filtro"
            opcoes={ABAS}
            valor={aba}
            aoMudar={setAba}
          />
        </div>
      }
      className="min-w-0 flex-[999_1_560px] max-md:hidden"
    >
      {consulta.isError && (
        <p role="alert" className="text-body">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando as empresas…
        </p>
      )}
      {consulta.data && linhas.length === 0 && (
        <p className="py-6 text-center text-body text-ink-muted">
          Nenhuma empresa nesta aba.
        </p>
      )}
      {linhas.length > 0 && (
        <div className="overflow-x-auto [&_td:last-child]:sticky [&_td:last-child]:right-0 [&_td:last-child]:bg-surface [&_td:last-child]:pl-6 [&_td:last-child]:shadow-[-12px_0_12px_-8px_rgb(0_0_0/0.16)] [&_th:last-child]:sticky [&_th:last-child]:right-0 [&_th:last-child]:bg-surface [&_th:last-child]:pl-6 [&_td:nth-last-child(2)]:pr-6">
          <DataTable
            legenda="Empresas"
            colunas={COLUNAS_RESUMIDAS}
            linhas={linhas}
            chaveDaLinha={(e) => String(e.id)}
          />
        </div>
      )}
    </Panel>
  );
}

/** Visão geral do painel da plataforma (`Plataforma`): números do mês, funil de implantação, quem precisa de atenção e as empresas. */
export function VisaoGeral() {
  const router = useRouter();
  const [busca, setBusca] = useState("");
  const consulta = useQuery({
    queryKey: ["plataforma", "visao-geral"],
    queryFn: () => plataforma.visaoGeral(),
    refetchOnWindowFocus: true,
  });
  const v = consulta.data;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-center gap-4">
        <div className="min-w-0 flex-1">
          <h1 className="text-title md:text-display">Visão da plataforma</h1>
          <p className="mt-1.5 mb-0 text-body text-ink-muted">
            {v
              ? `${mesPorExtenso(v.mes)} · todas as empresas assinantes`
              : "Todas as empresas assinantes"}
          </p>
        </div>
        <form
          role="search"
          className="hidden w-[300px] md:block"
          onSubmit={(e) => {
            e.preventDefault();
            const texto = busca.trim();
            router.push(
              texto
                ? `/plataforma/empresas?busca=${encodeURIComponent(texto)}`
                : "/plataforma/empresas",
            );
          }}
        >
          <SearchField
            placeholder="Empresa, CNPJ ou subdomínio"
            aria-label="Buscar empresa"
            atalho={false}
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            cheio
          />
        </form>
      </header>

      {consulta.isError && (
        <p
          role="alert"
          className="rounded-lg bg-critical-soft p-4 text-body text-critical-ink"
        >
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando os números…
        </p>
      )}

      {v && (
        <>
          <section className="wl-panel" aria-label="Indicadores">
            <Indicadores v={v} />
            <Funil v={v.funil} />
          </section>
          <div className="flex flex-wrap items-start gap-6">
            <ListaDaVisaoGeral />
            <Panel
              titulo="Precisam de você"
              className="min-w-0 flex-[1_1_320px]"
            >
              <div className="flex flex-col gap-2">
                {v.precisam_de_voce.map((c) => (
                  <Cartao key={c.codigo} c={c} />
                ))}
              </div>
              <p className="mt-3.5 mb-0 text-caption text-ink-muted">
                Entrar na conta de um cliente para dar suporte exige o motivo e
                fica registrado na auditoria dele.
              </p>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
