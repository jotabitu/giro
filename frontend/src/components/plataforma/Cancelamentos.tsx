"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { CalendarDays } from "lucide-react";
import { DataTable, Icone, KpiGrid, KpiTile, ProgressBar, type ColunaTabela } from "@/design-system";
import { plataforma, type CancelamentosDoMes } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { useFiltrosNaUrl } from "@/lib/filtros-url";
import { dinheiro, percentual } from "@/lib/formatos";
import { mesPorExtenso, nomeDoMes, nomeDaEmpresa, plural, taxaDeCancelamento } from "@/lib/painel-plataforma";

// Referência: docs/telas/html/Plat-Cancelamentos-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "GET cancelamentos/" (PLT-06, PLT-10).
// Só leitura. Sem "Ficaram após a oferta", "Oferta", frase do cliente, "Média de 12 meses", "Ligar" e "Exportar" (L2-2, P12).

type Saindo = CancelamentosDoMes["saindo"][number];

const MES_VALIDO = /^\d{4}-(0[1-9]|1[0-2])$/;

/** O mês de hoje e os 11 anteriores, de `AAAA-MM`; o mês de hoje é o que a API devolveu sem `?mes=`. */
export function mesesDoSeletor(hoje: string): { valor: string; iso: string }[] {
  const [ano = 0, mes = 1] = hoje.split("-").map(Number);
  return Array.from({ length: 12 }, (_, i) => {
    const total = ano * 12 + (mes - 1) - i;
    const a = Math.floor(total / 12);
    const m = (total % 12) + 1;
    const valor = `${a}-${String(m).padStart(2, "0")}`;
    return { valor, iso: `${valor}-01` };
  });
}

const valorPorMes = (s: Saindo) => (s.valor_mensal_centavos === null ? "Em teste" : `${dinheiro(s.valor_mensal_centavos)} por mês`);

const Abrir = ({ s }: { s: Saindo }) => (
  <Link href={`/empresas/${s.empresa.id}`} aria-label={`Abrir ${nomeDaEmpresa({ nome_exibicao: s.empresa.nome_exibicao, cnpj: null })}`} className="wl-btn wl-btn--quiet wl-btn--sm">
    Abrir
  </Link>
);

const COLUNAS: ColunaTabela<Saindo>[] = [
  {
    chave: "empresa",
    titulo: "Empresa",
    celula: (s) => (
      <span>
        <span className="wl-cell-main">{nomeDaEmpresa({ nome_exibicao: s.empresa.nome_exibicao, cnpj: null })}</span>
        <span className="wl-cell-sub">{s.plano?.nome ?? "—"}</span>
      </span>
    ),
  },
  {
    chave: "quando",
    titulo: "Quando sai",
    celula: (s) => (
      <span>
        <span className="wl-cell-main">{s.rotulo}</span>
        <span className="wl-cell-sub">{valorPorMes(s)}</span>
      </span>
    ),
  },
  { chave: "motivo", titulo: "Motivo", celula: (s) => s.motivo?.rotulo ?? "—" },
  { chave: "abrir", titulo: "", celula: (s) => <Abrir s={s} /> },
];

/** Uma linha com o rótulo, o número e a barra do percentual que a API mandou. */
function LinhaDeBarra({ rotulo, empresas, pct }: { rotulo: string; empresas: number; pct: string | null }) {
  return (
    <li className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-3 text-body">
        <span>{rotulo}</span>
        <span className="whitespace-nowrap text-ink-muted">
          {empresas}
          {pct !== null && ` · ${percentual(pct)}`}
        </span>
      </div>
      <ProgressBar rotulo={rotulo} valor={pct === null ? 0 : Number(pct)} />
    </li>
  );
}

/** Cancelamentos (`Plat-Cancelamentos`): taxa e receita do mês, quem está saindo e os 12 meses por motivo e por tempo de casa. */
export function Cancelamentos() {
  const { valor, definir } = useFiltrosNaUrl();
  const mesNaUrl = valor("mes");
  const mes = mesNaUrl && MES_VALIDO.test(mesNaUrl) ? mesNaUrl : undefined;
  const consulta = useQuery({ queryKey: ["plataforma", "cancelamentos", mes ?? null], queryFn: () => plataforma.cancelamentos(mes), placeholderData: (anterior) => anterior });
  // Com `?mes=`, o mês de hoje (de onde o seletor sai) vem da consulta sem mês.
  const padrao = useQuery({ queryKey: ["plataforma", "cancelamentos", null], queryFn: () => plataforma.cancelamentos(), enabled: mes !== undefined });
  const d = consulta.data;
  const hoje = mes === undefined ? d?.mes : padrao.data?.mes;
  const opcoes = hoje ? mesesDoSeletor(hoje.slice(0, 7)) : [];
  const nomeDoMesEscolhido = d ? nomeDoMes(d.mes) : "";
  const saindo = d?.saindo ?? [];
  const primeiros3Meses = d?.quando_saem.faixas.find((f) => f.faixa === "ate_3_meses")?.percentual ?? null;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-title md:text-display">Cancelamentos</h1>
          <p className="mt-1.5 mb-0 text-body text-ink-muted">Quem está saindo, por quê e quanto tempo ficou</p>
        </div>
        {d && opcoes.length > 0 && (
          <label className="wl-btn w-full justify-between md:w-auto">
            <Icone de={CalendarDays} />
            <select aria-label="Mês" value={d.mes.slice(0, 7)} onChange={(e) => definir({ mes: e.target.value === hoje?.slice(0, 7) ? null : e.target.value })} className="cursor-pointer border-0 bg-transparent font-[inherit] text-[inherit] outline-none">
              {opcoes.map((o) => (
                <option key={o.valor} value={o.valor}>
                  {mesPorExtenso(o.iso)}
                </option>
              ))}
            </select>
          </label>
        )}
      </header>

      {consulta.isError && (
        <p role="alert" className="text-body">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando os cancelamentos…
        </p>
      )}

      {d && (
        <>
          <section className="flex flex-col gap-2 rounded-xl bg-solid p-5 text-on-solid md:hidden" aria-label={`Taxa de ${nomeDoMesEscolhido}`}>
            <span className="text-caption text-on-solid-muted">Taxa de {nomeDoMesEscolhido}</span>
            <span className="text-display">{taxaDeCancelamento(d.taxa.taxa_percentual)}</span>
            <span className="text-caption text-on-solid-muted">
              {d.taxa.empresas_pagantes === null ? "" : `${d.taxa.cancelamentos} de ${plural(d.taxa.empresas_pagantes, "pagante", "pagantes")} · `}
              {dinheiro(d.receita_que_sai.valor_centavos)} por mês
            </span>
          </section>
          <div className="hidden md:block">
          <KpiGrid colunas={2}>
            <KpiTile destaque rotulo={`Taxa de ${nomeDoMesEscolhido}`} valor={taxaDeCancelamento(d.taxa.taxa_percentual)} contexto={d.taxa.empresas_pagantes === null ? undefined : `${d.taxa.cancelamentos} de ${plural(d.taxa.empresas_pagantes, "pagante", "pagantes")}`} />
            <KpiTile rotulo="Receita que sai" valor={dinheiro(d.receita_que_sai.valor_centavos)} contexto="por mês" />
          </KpiGrid>
          </div>

          <section className="md:wl-panel flex flex-col gap-4" aria-label="Saindo">
            <div>
              <h2 className="wl-panel__title">Saindo</h2>
              <p className="mt-1 mb-0 text-caption text-ink-muted">Continuam usando até a data. Ainda dá para conversar.</p>
              {saindo.length > 0 && (
                <p className="mt-2 mb-0 text-caption text-ink-muted md:hidden">
                  {saindo.length} saindo · {dinheiro(d.receita_que_sai.valor_centavos)} por mês
                </p>
              )}
            </div>
            {saindo.length === 0 ? (
              <p className="m-0 py-2 text-body text-ink-muted">Nenhuma empresa com cancelamento marcado.</p>
            ) : (
              <>
                <ul className="m-0 flex list-none flex-col gap-3 p-0 md:hidden" aria-label="Empresas saindo">
                  {saindo.map((s) => (
                    <li key={s.empresa.id} className="flex flex-col gap-2 rounded-lg bg-surface p-4">
                      <div className="flex items-start justify-between gap-3">
                        <span>
                          <span className="wl-cell-main">{s.empresa.nome_exibicao ?? "Empresa apagada"}</span>
                          <span className="wl-cell-sub">{s.plano?.nome ?? "—"}</span>
                        </span>
                        <span className="whitespace-nowrap text-body">{valorPorMes(s)}</span>
                      </div>
                      <div className="text-body">{s.rotulo}</div>
                      {s.motivo && <div className="wl-cell-sub">{s.motivo.rotulo}</div>}
                      <div className="self-start">
                        <Abrir s={s} />
                      </div>
                    </li>
                  ))}
                </ul>
                <div className="hidden overflow-x-auto md:block [&_table]:min-w-[640px]">
                  <DataTable legenda="Empresas com cancelamento marcado" colunas={COLUNAS} linhas={saindo} chaveDaLinha={(s) => String(s.empresa.id)} />
                </div>
              </>
            )}
          </section>

          <div className="grid gap-6 md:grid-cols-2">
            <section className="wl-panel flex flex-col gap-4" aria-label="Por que cancelam">
              <div>
                <h2 className="wl-panel__title">Por que cancelam</h2>
                <p className="mt-1 mb-0 text-caption text-ink-muted">Últimos 12 meses · {plural(d.por_que_cancelam.cancelamentos, "cancelamento", "cancelamentos")}</p>
              </div>
              {d.por_que_cancelam.cancelamentos === 0 ? (
                <p className="m-0 text-body text-ink-muted">Nenhum cancelamento nos últimos 12 meses.</p>
              ) : (
                <ul className="m-0 flex list-none flex-col gap-4 p-0">
                  {d.por_que_cancelam.motivos.map((m) => (
                    <LinhaDeBarra key={m.codigo} rotulo={m.rotulo} empresas={m.empresas} pct={m.percentual} />
                  ))}
                </ul>
              )}
            </section>
            <section className="wl-panel flex flex-col gap-4" aria-label="Quando saem">
              <div>
                <h2 className="wl-panel__title">Quando saem</h2>
                <p className="mt-1 mb-0 text-caption text-ink-muted">Tempo de casa de quem cancelou em 12 meses</p>
              </div>
              {d.quando_saem.cancelamentos === 0 ? (
                <p className="m-0 text-body text-ink-muted">Nenhum cancelamento nos últimos 12 meses.</p>
              ) : (
                <>
                  <ul className="m-0 flex list-none flex-col gap-4 p-0">
                    {d.quando_saem.faixas.map((f) => (
                      <LinhaDeBarra key={f.faixa} rotulo={f.rotulo} empresas={f.empresas} pct={f.percentual} />
                    ))}
                  </ul>
                  {primeiros3Meses !== null && <p className="m-0 text-body">{taxaDeCancelamento(primeiros3Meses)} saem nos 3 primeiros meses.</p>}
                </>
              )}
            </section>
          </div>

          <p className="m-0 text-caption text-ink-muted">O motivo é escolhido por quem cancela, na tela Cancelar assinatura. Quem cancela continua com acesso até o fim do período pago.</p>
        </>
      )}
    </div>
  );
}
