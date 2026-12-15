"use client";

import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { StatusBadge } from "@/design-system";
import { importacao, type Importacao, type LinhaDaImportacao } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { COLUNAS_DA_CONFERENCIA, filtrosDaImportacao, rotuloDoCampo, valorDaCelula, type FiltroDeLinhas } from "@/lib/importacao";

const tomDaLinha = (l: LinhaDaImportacao) => (l.status === "com_erro" ? "critico" : l.status === "ja_cadastrado" || l.avisos.length > 0 ? "alerta" : l.status === "pronta" || l.status === "importada" ? "sucesso" : "neutro");

/** IMP-11: a célula com erro vira campo; ao sair dela, a API confere a linha na hora. */
function CampoDeCorrecao({ imp, linha, campo }: { imp: Importacao; linha: LinhaDaImportacao; campo: string }) {
  const cliente = useQueryClient();
  const original = linha.dados[campo] ?? "";
  const [valor, setValor] = useState(original);
  const corrigir = useMutation({
    mutationFn: (v: string) => importacao.corrigir(imp.id, linha.numero, { [campo]: v.trim() }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["importacao"] }),
  });
  return (
    <>
      <input
        className="wl-input wl-mono !h-[34px] !w-[104px] !border-critical !px-2.5 !text-[14px] max-md:!h-[44px] max-md:!w-full"
        aria-label={`Corrigir ${rotuloDoCampo(campo)} da linha ${linha.numero}`}
        value={valor}
        disabled={corrigir.isPending}
        onChange={(e) => setValor(e.target.value)}
        onBlur={() => valor.trim() !== original.trim() && corrigir.mutate(valor)}
      />
      {corrigir.isError && (
        <span role="alert" className="mt-1 block text-caption text-critical-ink">
          {mensagemDoErro(corrigir.error)}
        </span>
      )}
    </>
  );
}

/** "Corrigir 2 linhas" no celular (e "Para ver · 5" em clientes): um bloco por linha, com o campo largo. Os números e os motivos vêm da API. */
function CorrigirNoCelular({ imp, podeCorrigir }: { imp: Importacao; podeCorrigir: boolean }) {
  const clientes = imp.tipo === "clientes";
  const c = imp.contagens;
  const total = clientes ? c.para_ver : c.com_erro;
  const status = clientes ? (["com_erro", "ja_cadastrado"] as const) : (["com_erro"] as const);
  const consultas = useQueries({
    queries: status.map((s) => ({ queryKey: ["importacao", "linhas", imp.id, "celular", s, c.prontas, c.com_erro, c.ja_cadastrados], queryFn: () => importacao.linhas(imp.id, s), enabled: total > 0 })),
  });
  const linhas = consultas.flatMap((q) => q.data ?? []).sort((a, b) => a.numero - b.numero);
  if (total === 0) return null;
  const rotuloDe = (campo: string) => {
    const r = imp.colunas?.opcoes.find((o) => o.campo === campo)?.rotulo ?? rotuloDoCampo(campo);
    return r.charAt(0).toUpperCase() + r.slice(1);
  };
  return (
    <section aria-label={clientes ? "Para ver" : "Corrigir linhas"} className="flex flex-col gap-3 rounded-[28px] bg-surface p-5 md:hidden max-md:order-3">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="m-0 text-body font-semibold">{clientes ? `Para ver · ${total}` : `Corrigir ${total === 1 ? "1 linha" : `${total} linhas`}`}</h3>
        <span className="text-caption text-ink-muted">{c.prontas === 1 ? "1 já pronta" : `${c.prontas} já prontas`}</span>
      </div>
      {consultas.some((q) => q.isPending) && <p className="m-0 text-caption text-ink-muted">Carregando as linhas…</p>}
      {linhas.map((l) => {
        const erro = l.status === "com_erro" ? l.erros[0] : undefined;
        const motivo = erro?.resumo ?? l.situacao;
        if (!erro)
          return (
            <div key={l.numero} className="flex items-center justify-between gap-3 rounded-md bg-warning-soft p-3 text-caption text-warning-ink">
              <b className="text-body font-semibold text-ink">Linha {l.numero}</b>
              <span className="text-right">{[l.dados.nome, motivo].filter(Boolean).join(" ")}</span>
            </div>
          );
        return (
          <div key={l.numero} className="flex flex-col gap-2 rounded-md bg-critical-soft p-3">
            <div className="flex items-baseline justify-between gap-3 text-caption">
              <b className="text-body font-semibold text-ink">Linha {l.numero}</b>
              <span className="text-right text-ink-muted">{motivo}</span>
            </div>
            <span className="text-caption text-ink-muted">{rotuloDe(erro.campo)}</span>
            {podeCorrigir ? <CampoDeCorrecao imp={imp} linha={l} campo={erro.campo} /> : <span className="wl-mono">{l.dados[erro.campo] || "—"}</span>}
          </div>
        );
      })}
    </section>
  );
}

/** "3 · Conferir": os filtros e as linhas que a API devolve. A tela não conta nem decide status de linha. */
export function ConferenciaDeLinhas({ imp, podeCorrigir }: { imp: Importacao; podeCorrigir: boolean }) {
  const [filtro, setFiltro] = useState<FiltroDeLinhas | null>(null);
  const padrao: FiltroDeLinhas = imp.contagens.com_erro > 0 ? "com_erro" : imp.contagens.ja_cadastrados > 0 ? "ja_cadastrado" : "todas";
  const ativo = filtro ?? padrao;
  const c = imp.contagens;
  const linhas = useQuery({
    queryKey: ["importacao", "linhas", imp.id, ativo, c.prontas, c.com_erro, c.ja_cadastrados, c.ignoradas, c.importadas],
    queryFn: () => importacao.linhas(imp.id, ativo === "todas" ? undefined : ativo),
  });
  const colunas = COLUNAS_DA_CONFERENCIA[imp.tipo];
  const mostradas = (linhas.data ?? []).slice(0, 200);

  function celula(l: LinhaDaImportacao, col: (typeof colunas)[number]) {
    const erro = l.status === "com_erro" ? l.erros.find((e) => col.campos.includes(e.campo)) : undefined;
    if (erro && podeCorrigir) return <CampoDeCorrecao imp={imp} linha={l} campo={erro.campo} />;
    return <span className={`${col.mono ? "wl-mono" : ""} ${erro ? "rounded-sm bg-critical-soft px-1.5 py-0.5 text-critical-ink" : ""}`}>{valorDaCelula(l.dados, col.campos) || "—"}</span>;
  }

  /** Erro numa coluna que a tabela não mostra (e-mail, CEP...): o campo vai junto da situação. */
  function correcaoExtra(l: LinhaDaImportacao) {
    const erro = l.status === "com_erro" ? l.erros[0] : undefined;
    if (!erro || !podeCorrigir || colunas.some((col) => col.campos.includes(erro.campo))) return null;
    return <CampoDeCorrecao imp={imp} linha={l} campo={erro.campo} />;
  }

  return (
    <>
      <CorrigirNoCelular imp={imp} podeCorrigir={podeCorrigir} />
      <section aria-label="Conferir" className="hidden flex-col gap-4 md:flex">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <h3 className="m-0 text-body font-semibold">3 · Conferir</h3>
          <div role="group" aria-label="Filtrar linhas" className="ml-auto flex flex-wrap gap-2">
            {filtrosDaImportacao(imp).map((f) => (
              <button key={f.valor} type="button" aria-pressed={ativo === f.valor} onClick={() => setFiltro(f.valor)} className={`inline-flex h-[38px] items-center rounded-pill px-4 text-caption ${ativo === f.valor ? "bg-solid text-on-solid" : "bg-surface-sunken text-ink"}`}>
                {f.rotulo}
              </button>
            ))}
          </div>
        </div>
        {linhas.isPending && <p className="m-0 text-caption text-ink-muted">Carregando as linhas…</p>}
        {linhas.isError && (
          <p role="alert" className="m-0 text-caption text-critical-ink">
            {mensagemDoErro(linhas.error)}
          </p>
        )}
        {linhas.data && mostradas.length === 0 && <p className="m-0 text-caption text-ink-muted">Nenhuma linha neste filtro.</p>}

        {mostradas.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-caption">
              <thead>
                <tr className="bg-surface-sunken text-left text-ink-muted">
                  <th className="rounded-l-md px-3 py-2.5 font-normal">Linha</th>
                  {colunas.map((col) => (
                    <th key={col.titulo} className="px-3 py-2.5 font-normal">
                      {col.titulo}
                    </th>
                  ))}
                  <th className="rounded-r-md px-3 py-2.5 font-normal">Situação</th>
                </tr>
              </thead>
              <tbody>
                {mostradas.map((l) => (
                  <tr key={l.numero} className={`border-b border-line ${l.status === "com_erro" ? "bg-critical-soft/40" : l.status === "ja_cadastrado" || l.avisos.length > 0 ? "bg-warning-soft/40" : ""}`}>
                    <td className="wl-mono px-3 py-2.5">{l.numero}</td>
                    {colunas.map((col) => (
                      <td key={col.titulo} className="px-3 py-2.5 whitespace-nowrap">
                        {celula(l, col)}
                      </td>
                    ))}
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <StatusBadge tom={tomDaLinha(l)}>{l.situacao}</StatusBadge>
                      {correcaoExtra(l) && <div className="mt-1">{correcaoExtra(l)}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {linhas.data && linhas.data.length > mostradas.length && <p className="m-0 text-caption text-ink-muted">{`Mostrando as primeiras ${mostradas.length} de ${linhas.data.length} linhas. Use os filtros para ver as outras.`}</p>}
        {podeCorrigir && c.com_erro > 0 && <p className="m-0 text-caption text-ink-muted">Corrija direto na célula vermelha. A linha passa para pronta na hora.</p>}
        {imp.tipo === "veiculos" && <p className="m-0 text-caption text-ink-muted">Placa ou chassi que já existe na frota é tratado como erro: veículo não se atualiza por planilha, para não mexer em locações em andamento.</p>}
      </section>
    </>
  );
}
