"use client";

import { useQuery } from "@tanstack/react-query";
import { SlidersHorizontal, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button, DataTable, Gaveta, Icone, KpiGrid, KpiTile, SearchField, SegmentedControl } from "@/design-system";
import { CampoSelecao } from "@/components/lista/CampoSelecao";
import { Paginacao } from "@/components/lista/Paginacao";
import { plataforma, type FiltroDeEmpresas, type PodeComCriarEmpresa } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { useBuscaNaUrl, useFiltrosNaUrl } from "@/lib/filtros-url";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { ABAS_DE_EMPRESAS, ESTADOS_DE_EMPRESA, ORDENS_DE_EMPRESAS, type AbaDeEmpresas, type OrdemDeEmpresas } from "@/lib/painel-plataforma";
import { COLUNAS_COMPLETAS } from "./colunasDeEmpresas";

// Referência: docs/telas/html/Plat-Empresas-Desktop.dc.html e Plat-Empresas-Mobile.dc.html. Contrato: docs/api/plataforma.md, "GET empresas/".
// Contagens, situação e tom vêm da API. Sem "Exportar" (AUD-07, fase 2). "Criar empresa" só aparece com `pode.criar_empresa` (leva 2, só o Dono).

/** Os cartões da Visão geral abrem esta lista com `?codigo=`; o rótulo é o do cartão. */
const ROTULO_DO_CODIGO: Record<string, string> = {
  implantacao_parada: "Implantações paradas",
  fatura_atrasada: "Assinaturas atrasadas",
  perto_do_limite: "Perto do limite do plano",
};

type Codigo = NonNullable<FiltroDeEmpresas["codigo"]>;
const ordemValida = (v: string | null): OrdemDeEmpresas => ORDENS_DE_EMPRESAS.find((o) => o.valor === v)?.valor ?? "-ultimo_acesso_em";

/** Lista de empresas do painel (`Plat-Empresas`): abas por situação, busca, plano e ordem, paginada por cursor. */
export function ListaEmpresas() {
  const { eu } = useSessaoDoPainel();
  const { valor, definir, paginacao } = useFiltrosNaUrl();
  const aba = (ABAS_DE_EMPRESAS.find((a) => a.valor === valor("situacao"))?.valor ?? "todas") as AbaDeEmpresas;
  const codigo = valor("codigo") as Codigo | null;
  const plano = valor("plano");
  const estado = ESTADOS_DE_EMPRESA.find((e) => e.valor === valor("status"))?.valor ?? "";
  const ordem = ordemValida(valor("ordem"));
  const buscaNaUrl = valor("busca") ?? "";
  const cursor = valor("cursor") ?? undefined;
  const [busca, setBusca] = useBuscaNaUrl(definir, buscaNaUrl);
  const [filtrando, setFiltrando] = useState(false);

  const filtro: FiltroDeEmpresas = {
    situacao: aba === "todas" ? undefined : aba,
    codigo: codigo ?? undefined,
    plano: plano ? Number(plano) : undefined,
    status: estado || undefined,
    ordem,
    busca: buscaNaUrl || undefined,
    cursor,
  };
  const consulta = useQuery({ queryKey: ["plataforma", "empresas", filtro], queryFn: () => plataforma.empresas(filtro), placeholderData: (anterior) => anterior });
  const planos = useQuery({ queryKey: ["plataforma", "planos"], queryFn: () => plataforma.planos(), staleTime: 5 * 60_000 });
  const d = consulta.data;
  const c = d?.contagens;
  const linhas = d?.resultados ?? [];
  const opcoesDePlano = (planos.data ?? []).map((p) => ({ valor: String(p.id), rotulo: p.nome }));
  const filtrado = aba !== "todas" || codigo !== null || plano !== null || estado !== "" || buscaNaUrl !== "";
  // O total só é conhecido sem filtro além da aba: com busca, plano ou código, a API não manda o total do recorte.
  const total = c && codigo === null && plano === null && estado === "" && buscaNaUrl === "" ? c[ABAS_DE_EMPRESAS.find((a) => a.valor === aba)?.contagem ?? "todas"] : null;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-title md:text-display">Empresas</h1>
          <p className="mt-1.5 mb-0 text-body text-ink-muted">{c ? `${c.todas} assinantes · ${c.pagantes} pagantes · ${c.em_teste} em teste` : "Assinantes da plataforma"}</p>
        </div>
        {(eu.pode as PodeComCriarEmpresa).criar_empresa === true && (
          <Link href="/empresas/nova" className="wl-btn wl-btn--solid">
            Criar empresa
          </Link>
        )}
        <div className="w-full md:w-[300px]">
          <SearchField placeholder="Empresa, CNPJ ou subdomínio" aria-label="Empresa, CNPJ ou subdomínio" value={busca} onChange={(e) => setBusca(e.target.value)} atalho={false} cheio />
        </div>
      </header>

      {c && (
        <KpiGrid>
          <KpiTile rotulo="Ativas" valor={String(c.ativa)} contexto="pagando em dia" />
          <KpiTile rotulo="Em teste" valor={String(c.em_teste)} contexto="teste de 14 dias" />
          <KpiTile rotulo="Com problema" valor={String(c.com_problema)} contexto="atraso, limite ou parada" />
          <KpiTile rotulo="Saindo" valor={String(c.saindo)} contexto="cancelamento marcado" />
        </KpiGrid>
      )}

      <section className="md:wl-panel flex flex-col gap-4" aria-label="Empresas">
        <div className="flex flex-wrap items-center gap-3">
          <div className="max-w-full overflow-x-auto [&_button]:whitespace-nowrap">
            <SegmentedControl
              rotulo="Filtro"
              opcoes={ABAS_DE_EMPRESAS.map((a) => ({ valor: a.valor, rotulo: c ? `${a.rotulo} ${c[a.contagem]}` : a.rotulo }))}
              valor={aba}
              aoMudar={(v) => definir({ situacao: v === "todas" ? null : v, codigo: null })}
            />
          </div>
          <div className="ml-auto hidden flex-wrap items-center gap-2 md:flex">
            <select aria-label="Plano" value={plano ?? ""} onChange={(e) => definir({ plano: e.target.value })} className="wl-btn wl-btn--sm">
              <option value="">Plano: todos</option>
              {opcoesDePlano.map((o) => (
                <option key={o.valor} value={o.valor}>
                  Plano: {o.rotulo}
                </option>
              ))}
            </select>
            <select aria-label="Estado" value={estado} onChange={(e) => definir({ status: e.target.value })} className="wl-btn wl-btn--sm">
              <option value="">Estado: todos</option>
              {ESTADOS_DE_EMPRESA.map((o) => (
                <option key={o.valor} value={o.valor}>
                  Estado: {o.rotulo.toLowerCase()}
                </option>
              ))}
            </select>
            <select aria-label="Ordem" value={ordem} onChange={(e) => definir({ ordem: e.target.value === "-ultimo_acesso_em" ? null : e.target.value })} className="wl-btn wl-btn--sm">
              {ORDENS_DE_EMPRESAS.map((o) => (
                <option key={o.valor} value={o.valor}>
                  Ordenar: {o.rotulo.toLowerCase()}
                </option>
              ))}
            </select>
          </div>
          <button type="button" aria-label="Filtrar" onClick={() => setFiltrando(true)} className="wl-icon-btn wl-icon-btn--sm size-11 md:hidden">
            <Icone de={SlidersHorizontal} />
          </button>
        </div>

        {codigo && (
          <div className="flex">
            <button type="button" onClick={() => definir({ codigo: null })} className="wl-btn wl-btn--sm" aria-label="Tirar o filtro">
              {ROTULO_DO_CODIGO[codigo] ?? "Filtro por situação"}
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
            Carregando as empresas…
          </p>
        )}
        {d && linhas.length === 0 && <p className="py-6 text-center text-body text-ink-muted">{filtrado ? "Nenhuma empresa com esses filtros. Tire um filtro ou mude a busca." : "Nenhuma empresa ainda."}</p>}
        {d && linhas.length > 0 && (
          <>
            <div className="overflow-x-auto [&_table]:min-w-[720px]">
              <DataTable legenda="Empresas da plataforma" colunas={COLUNAS_COMPLETAS} linhas={linhas} chaveDaLinha={(e) => String(e.id)} />
            </div>
            <Paginacao texto={total === null ? `Mostrando ${linhas.length}` : `Mostrando ${linhas.length} de ${total}`} anterior={d.anterior} proximo={d.proximo} {...paginacao} />
          </>
        )}
      </section>

      {filtrando && (
        <Gaveta aberto aoFechar={() => setFiltrando(false)} titulo="Filtros" lado="baixo" acoes={<Button variante="solido" onClick={() => setFiltrando(false)}>Ver as empresas</Button>}>
          <div className="flex flex-col gap-4">
            <CampoSelecao rotulo="Plano" value={plano ?? ""} onChange={(e) => definir({ plano: e.target.value })} vazio="Todos" opcoes={opcoesDePlano} />
            <CampoSelecao rotulo="Estado" value={estado} onChange={(e) => definir({ status: e.target.value })} vazio="Todos" opcoes={ESTADOS_DE_EMPRESA.map((o) => ({ valor: o.valor, rotulo: o.rotulo }))} />
            <CampoSelecao rotulo="Ordenar por" value={ordem} onChange={(e) => definir({ ordem: e.target.value === "-ultimo_acesso_em" ? null : e.target.value })} opcoes={ORDENS_DE_EMPRESAS.map((o) => ({ valor: o.valor, rotulo: o.rotulo }))} />
          </div>
        </Gaveta>
      )}
    </div>
  );
}
