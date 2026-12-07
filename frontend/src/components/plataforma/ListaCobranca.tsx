"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import type { ReactNode } from "react";
import { DataTable, KpiGrid, KpiTile, SearchField, SegmentedControl, StatusBadge, type ColunaTabela } from "@/design-system";
import { Paginacao } from "@/components/lista/Paginacao";
import { plataforma, type AbaDeFaturas, type FaturaDaLista, type FiltroDeFaturas } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { useBuscaNaUrl, useFiltrosNaUrl } from "@/lib/filtros-url";
import { dataCurta, dinheiro } from "@/lib/formatos";
import { ABAS_DE_FATURAS, MARCOS_DA_REGUA, corDoAvatar, iniciaisDaEmpresa, nomeDaEmpresa, nomeDoMes, plural, tomDaSituacao } from "@/lib/painel-plataforma";

// Referência: docs/telas/html/Plat-Cobranca-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "GET faturas/" (PLT-14).
// Valores, contagens, situação e tom vêm da API; a tela não soma nem calcula. Sem "Exportar" (AUD-07) e sem "Editar régua" (PLT-20).

export const chaveDasFaturas = (f: FiltroDeFaturas) => ["plataforma", "faturas", f] as const;

const MES_VALIDO = /^\d{4}-(0[1-9]|1[0-2])$/;

const VAZIO_DA_ABA: Record<AbaDeFaturas, (mes: string) => string> = {
  todas: (mes) => `Nenhuma fatura em ${mes}.`,
  atrasadas: () => "Nenhuma fatura atrasada.",
  abertas: () => "Nenhuma fatura em aberto.",
  pagas: (mes) => `Nenhuma fatura paga em ${mes}.`,
};

/** A atrasada é âmbar (`alerta`); o vermelho fica para o que já suspendeu (referência `Plat-Cobranca`). Nas outras, o tom é o da API. */
const tomDaFatura = (f: FaturaDaLista) => (f.status === "atrasada" ? "alerta" : tomDaSituacao(f.situacao.tom));

const Empresa = ({ f }: { f: FaturaDaLista }) => (
  <span className="flex items-center gap-3 whitespace-nowrap">
    <span aria-hidden="true" style={{ background: corDoAvatar(f.empresa.id), color: "#fff" }} className="grid size-9 shrink-0 place-items-center rounded-md text-caption font-bold">
      {iniciaisDaEmpresa(f.empresa)}
    </span>
    <span>
      <span className="wl-cell-main">{nomeDaEmpresa(f.empresa)}</span>
      <span className="wl-cell-sub">{f.empresa.apagada ? "Dados apagados" : (f.plano?.nome ?? "—")}</span>
    </span>
  </span>
);

/** "Cobrar" em toda fatura com `acoes.cobrar` (aberta e atrasada, PLT-19; sólido na atrasada); "Recibo" na paga com `acoes.recibo`; "Ver" na que não tem nenhum dos dois. */
function Acao({ f }: { f: FaturaDaLista }) {
  const nome = `${f.codigo} de ${nomeDaEmpresa(f.empresa)}`;
  if (f.acoes.cobrar)
    return (
      <Link href={`/cobranca/${f.id}/cobrar`} aria-label={`Cobrar ${nome}`} className={f.status === "atrasada" ? "wl-btn wl-btn--solid wl-btn--sm" : "wl-btn wl-btn--quiet wl-btn--sm"}>
        Cobrar
      </Link>
    );
  if (f.status === "paga" && f.acoes.recibo)
    return (
      <Link href={`/cobranca/${f.id}`} aria-label={`Recibo de ${nome}`} className="wl-btn wl-btn--quiet wl-btn--sm">
        Recibo
      </Link>
    );
  return (
    <Link href={`/cobranca/${f.id}`} aria-label={`Ver ${nome}`} className="wl-btn wl-btn--quiet wl-btn--sm">
      Ver
    </Link>
  );
}

const COLUNAS: ColunaTabela<FaturaDaLista>[] = [
  { chave: "empresa", titulo: "Empresa", celula: (f) => <Empresa f={f} /> },
  {
    chave: "codigo",
    titulo: "Fatura",
    celula: (f) => (
      <span>
        <Link href={`/cobranca/${f.id}`} className="wl-mono">
          {f.codigo}
        </Link>
        <span className="wl-cell-sub">vence {dataCurta(f.vencimento)}</span>
      </span>
    ),
  },
  { chave: "valor", titulo: "Valor", celula: (f) => dinheiro(f.valor_centavos) },
  { chave: "forma", titulo: "Forma", celula: (f) => f.forma_rotulo ?? "—" },
  {
    chave: "situacao",
    titulo: "Situação",
    celula: (f) => (
      <span>
        <StatusBadge tom={tomDaFatura(f)} compacto>
          {f.situacao.rotulo}
        </StatusBadge>
        {f.situacao.detalhe && <span className="wl-cell-sub">{f.situacao.detalhe}</span>}
      </span>
    ),
  },
  { chave: "acao", titulo: "", celula: (f) => <Acao f={f} /> },
];

/**
 * Cobrança das assinaturas (`Plat-Cobranca`): cartões do mês, faturas por aba e a régua só para ler. `sobre` é a gaveta ou o diálogo
 * da fatura, do Cobrar e do Cobrar todas atrasadas, que abrem sobre esta lista (as telas de referência têm a lista no fundo).
 */
export function ListaCobranca({ sobre }: { sobre?: ReactNode }) {
  const { valor, definir, paginacao } = useFiltrosNaUrl();
  const aba = ABAS_DE_FATURAS.find((a) => a.valor === valor("aba"))?.valor ?? "todas";
  const mesNaUrl = valor("mes");
  const buscaNaUrl = valor("busca") ?? "";
  const [busca, setBusca] = useBuscaNaUrl(definir, buscaNaUrl);

  const filtro: FiltroDeFaturas = { aba, mes: mesNaUrl && MES_VALIDO.test(mesNaUrl) ? mesNaUrl : undefined, busca: buscaNaUrl || undefined, cursor: valor("cursor") ?? undefined };
  const consulta = useQuery({ queryKey: chaveDasFaturas(filtro), queryFn: () => plataforma.faturas(filtro), placeholderData: (anterior) => anterior });
  const d = consulta.data;
  const r = d?.resumo;
  const mes = d ? nomeDoMes(d.mes) : "";
  const linhas = d?.resultados ?? [];

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-title md:text-display">
            <span className="md:hidden">Cobrança</span>
            <span className="hidden md:inline">Cobrança das assinaturas</span>
          </h1>
          <p className="mt-1.5 mb-0 text-body text-ink-muted">{d ? (
              <>
                <span className="md:hidden">Faturas de {mes}</span>
                <span className="hidden md:inline">Vencem em {mes}, mais as atrasadas de qualquer mês · cobradas pelo Asaas</span>
              </>
            ) : (
              "Faturas das assinaturas"
            )}
          </p>
        </div>
        {r && r.atrasadas > 0 && (
          <Link href="/cobranca/cobrar-atrasadas" className="wl-btn wl-btn--solid w-full md:w-auto">
            Cobrar todas atrasadas
          </Link>
        )}
      </header>

      {r && d && (
        <section className="flex flex-col gap-3 rounded-xl bg-solid p-5 text-on-solid md:hidden" aria-label={`Recebido em ${mes}`}>
          <span className="text-caption text-on-solid-muted">Recebido em {mes}</span>
          <span className="text-display">{dinheiro(r.recebido_centavos)}</span>
          <div className="relative h-2 overflow-hidden rounded-full" role="progressbar" aria-label={`Faturas pagas em ${mes}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={r.faturas_do_mes > 0 ? Math.round((r.faturas_pagas / r.faturas_do_mes) * 100) : 0}>
            <div className="absolute inset-0 bg-on-solid opacity-25" />
            <div className="absolute inset-y-0 left-0 bg-on-solid" style={{ width: `${r.faturas_do_mes > 0 ? (r.faturas_pagas / r.faturas_do_mes) * 100 : 0}%` }} />
          </div>
          <span className="text-caption text-on-solid-muted">
            {r.faturas_pagas} de {plural(r.faturas_do_mes, "fatura", "faturas")} · {r.em_aberto} em aberto · {plural(r.atrasadas, "atrasada", "atrasadas")}
          </span>
        </section>
      )}
      {r && (
        <div className="hidden md:block">
        <KpiGrid>
          <KpiTile destaque rotulo={`Recebido em ${mes}`} valor={dinheiro(r.recebido_centavos)} contexto={`${r.faturas_pagas} de ${plural(r.faturas_do_mes, "fatura", "faturas")}`} />
          <KpiTile rotulo="Em aberto" valor={String(r.em_aberto)} contexto="ainda no prazo" />
          <KpiTile rotulo="Atrasadas" valor={String(r.atrasadas)} contexto={r.suspendem_em_3_dias > 0 ? `${r.suspendem_em_3_dias} ${r.suspendem_em_3_dias === 1 ? "suspende" : "suspendem"} em 3 dias` : "de qualquer mês"} />
          <KpiTile rotulo="Cartão recusado" valor={String(r.cartao_recusado)} contexto={r.nova_tentativa_amanha > 0 ? "nova tentativa amanhã" : "nenhuma recusa"} />
        </KpiGrid>
        </div>
      )}

      <section className="md:wl-panel flex flex-col gap-4" aria-label="Faturas">
        <div className="flex flex-wrap items-center gap-3">
          <div className="max-w-full overflow-x-auto [&_button]:whitespace-nowrap">
            <SegmentedControl rotulo="Filtro" opcoes={ABAS_DE_FATURAS.map((a) => ({ valor: a.valor, rotulo: d ? `${a.rotulo} ${d.contagens[a.valor]}` : a.rotulo }))} valor={aba} aoMudar={(v) => definir({ aba: v === "todas" ? null : v })} />
          </div>
          <div className="w-full md:ml-auto md:w-[240px]">
            <SearchField placeholder="Empresa ou fatura" aria-label="Empresa ou fatura" value={busca} onChange={(e) => setBusca(e.target.value)} atalho={false} cheio />
          </div>
        </div>

        {consulta.isError && (
          <p role="alert" className="text-body">
            {mensagemDoErro(consulta.error)}
          </p>
        )}
        {consulta.isPending && (
          <p className="text-body text-ink-muted" aria-busy="true">
            Carregando as faturas…
          </p>
        )}
        {d && linhas.length === 0 && <p className="py-6 text-center text-body text-ink-muted">{buscaNaUrl ? "Nenhuma fatura encontrada." : VAZIO_DA_ABA[aba](mes)}</p>}
        {d && linhas.length > 0 && (
          <>
            <ul className="m-0 flex list-none flex-col gap-3 p-0 md:hidden" aria-label="Faturas">
              {linhas.map((f) => (
                <li key={String(f.id)} className="flex flex-col gap-3 rounded-lg bg-surface p-4">
                  <div className="flex items-start justify-between gap-3">
                    <Empresa f={f} />
                    <span className="whitespace-nowrap">{dinheiro(f.valor_centavos)}</span>
                  </div>
                  <div className="wl-cell-sub">
                    <Link href={`/cobranca/${f.id}`} className="wl-mono">
                      {f.codigo}
                    </Link>{" "}
                    · vence {dataCurta(f.vencimento)}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge tom={tomDaFatura(f)} compacto>
                      {f.situacao.rotulo}
                    </StatusBadge>
                    {f.situacao.detalhe && <span className="wl-cell-sub">{f.situacao.detalhe}</span>}
                  </div>
                  <div className="self-start">
                    <Acao f={f} />
                  </div>
                </li>
              ))}
            </ul>
            <div className="hidden overflow-x-auto md:block [&_table]:min-w-[900px]">
              <DataTable legenda="Faturas das assinaturas" colunas={COLUNAS} linhas={linhas} chaveDaLinha={(f) => String(f.id)} />
            </div>
            <Paginacao texto={`Mostrando ${linhas.length}`} anterior={d.anterior} proximo={d.proximo} {...paginacao} />
          </>
        )}
      </section>

      <section className="wl-panel" aria-label="Régua de cobrança">
        <h2 className="wl-panel__title">Régua de cobrança</h2>
        <p className="mt-1 mb-4 text-caption text-ink-muted">Automática para todas as empresas. Na suspensão, a empresa só vê e exporta os dados.</p>
        <ol className="m-0 grid list-none grid-cols-2 gap-1.5 p-0 md:grid-cols-5">
          {MARCOS_DA_REGUA.map((m, i) => (
            <li key={m.marco} className={`rounded-lg p-3 ${i === MARCOS_DA_REGUA.length - 1 ? "bg-solid text-on-solid" : "bg-surface-sunken text-ink"}`}>
              <span className="block font-mono text-caption font-medium">{m.marco}</span>
              <span className="mt-1.5 block text-body font-medium">{m.titulo}</span>
              <span className="block text-caption opacity-70">{m.canais}</span>
            </li>
          ))}
        </ol>
      </section>

      {sobre}
    </div>
  );
}
