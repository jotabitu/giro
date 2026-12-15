"use client";

import { keepPreviousData, useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, Fragment, useContext, useRef, useState } from "react";
import { Button, Dialogo, StatusBadge } from "@/design-system";
import { importacao, type Importacao, type LinhaDaImportacao } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { COLUNAS_DA_CONFERENCIA, filtrosDaImportacao, rotuloDoCampo, valorDaCelula, type FiltroDeLinhas } from "@/lib/importacao";
import { atualizarLinhasEmSegundoPlano, CampoDaLinha, EstadoDaLinha, EstadoDasLinhas, linhaEditavel, removerLinha } from "./CampoDaLinha";

/** Quem pode tirar uma linha da importação (a ação é a mesma na tabela e no celular): `ignorar` da API, em linha pronta, com erro ou já cadastrada, nunca em linha já importada. */
const PedirExclusao = createContext<(linha: LinhaDaImportacao) => void>(() => {});

const tomDaLinha = (l: LinhaDaImportacao) => (l.status === "com_erro" ? "critico" : l.status === "ja_cadastrado" || l.avisos.length > 0 ? "alerta" : l.status === "pronta" || l.status === "importada" ? "sucesso" : "neutro");

const maiuscula = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);

/** Os campos da planilha, na ordem do modelo: `colunas.opcoes` da API (rótulo e chave). Importação antiga sem `colunas` usa as chaves da própria linha. */
function camposDaImportacao(imp: Importacao, linha: LinhaDaImportacao): { campo: string; rotulo: string }[] {
  // Só os campos que a planilha trouxe (chaves de `dados`, colunas ligadas) e os obrigatórios: coluna composta ("Ano de fabricação / modelo") e campo sem coluna não se editam aqui.
  const ligados = new Set((imp.colunas?.ligacoes ?? []).map((l) => l.campo));
  const opcoes = (imp.colunas?.opcoes ?? []).filter((o) => o.obrigatoria || o.campo in linha.dados || ligados.has(o.campo));
  if (opcoes.length > 0) return opcoes.map((o) => ({ campo: o.campo, rotulo: o.rotulo }));
  return Object.keys(linha.dados).map((campo) => ({ campo, rotulo: maiuscula(rotuloDoCampo(campo)) }));
}

/** Todos os campos de uma linha, cada um com o rótulo (IMP-11: qualquer campo de qualquer linha corrigível). */
function PainelDaLinha({ imp, linha }: { imp: Importacao; linha: LinhaDaImportacao }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" role="group" aria-label={`Todos os campos da linha ${linha.numero}`}>
      {camposDaImportacao(imp, linha).map((c) => (
        <label key={c.campo} className="flex flex-col gap-1 text-caption text-ink-muted">
          {c.rotulo}
          <CampoDaLinha imp={imp} linha={linha} campo={c.campo} variante="painel" rotulo={`${c.rotulo} da linha ${linha.numero}`} />
        </label>
      ))}
    </div>
  );
}

/** Uma linha no celular: o motivo, o campo com erro à mostra e "Editar os campos" para o resto. */
function LinhaNoCelular({ imp, linha, campoDoErro }: { imp: Importacao; linha: LinhaDaImportacao; campoDoErro?: string }) {
  const [aberta, setAberta] = useState(false);
  const pedirExclusao = useContext(PedirExclusao);
  const editavel = linhaEditavel(linha);
  const motivo = linha.erros[0]?.resumo ?? linha.situacao;
  const tom = linha.status === "com_erro" ? "bg-critical-soft" : linha.status === "ja_cadastrado" ? "bg-warning-soft" : "bg-surface-sunken";
  // Campo sem coluna na tabela (Renavam, e-mail...): só a mensagem e "Editar os campos"; a correção é no painel.
  const naTabela = (campo: string) => COLUNAS_DA_CONFERENCIA[imp.tipo].some((c) => c.campos.includes(campo));
  const rotuloDe = (campo: string) => camposDaImportacao(imp, linha).find((c) => c.campo === campo)?.rotulo ?? maiuscula(rotuloDoCampo(campo));
  return (
    <div className={`flex flex-col gap-2 rounded-md p-3 ${tom}`}>
      <div className="flex items-baseline justify-between gap-3 text-caption">
        <b className="text-body font-semibold text-ink">
          Linha {linha.numero} <span className="font-normal"><EstadoDaLinha numero={linha.numero} /></span>
        </b>
        <span className="text-right text-ink-muted">{linha.status === "ja_cadastrado" ? [linha.dados.nome, motivo].filter(Boolean).join(" ") : motivo}</span>
      </div>
      {campoDoErro && naTabela(campoDoErro) && editavel && !aberta && (
        <>
          <span className="text-caption text-ink-muted">{rotuloDe(campoDoErro)}</span>
          <CampoDaLinha imp={imp} linha={linha} campo={campoDoErro} rotulo={`Corrigir ${rotuloDoCampo(campoDoErro)} da linha ${linha.numero}`} />
        </>
      )}
      {editavel && (
        <div className="flex flex-wrap items-center gap-x-4">
          <button type="button" className="min-h-[44px] text-caption text-ink underline" aria-expanded={aberta} onClick={() => setAberta((x) => !x)}>
            {aberta ? "Fechar os campos" : "Editar os campos"}
          </button>
          <button type="button" className="min-h-[44px] text-caption text-ink underline" aria-label={`Excluir a linha ${linha.numero} da importação`} onClick={() => pedirExclusao(linha)}>
            Excluir
          </button>
        </div>
      )}
      {aberta && editavel && <PainelDaLinha imp={imp} linha={linha} />}
    </div>
  );
}

/** "Corrigir 2 linhas" no celular (e "Para ver · 5" em clientes): um bloco por linha, com o campo largo. Os números e os motivos vêm da API. */
function CorrigirNoCelular({ imp }: { imp: Importacao }) {
  const clientes = imp.tipo === "clientes";
  const c = imp.contagens;
  const total = clientes ? c.para_ver : c.com_erro;
  const status = clientes ? (["com_erro", "ja_cadastrado"] as const) : (["com_erro"] as const);
  // A chave não leva as contagens: corrigir uma linha troca só aquela linha (guardarLinha), sem refazer a lista nem piscar.
  const consultas = useQueries({
    queries: status.map((s) => ({ queryKey: ["importacao", "linhas", imp.id, "celular", s], queryFn: () => importacao.linhas(imp.id, s), enabled: total > 0, placeholderData: keepPreviousData })),
  });
  // Quem tinha erro continua na lista depois de corrigida (agora pronta) e guarda o campo que tinha erro.
  const campos = useRef<Record<number, string>>({});
  const linhas = consultas.flatMap((q) => q.data ?? []).filter((l) => l.status !== "ignorada").sort((a, b) => a.numero - b.numero);
  for (const l of linhas) if (l.erros[0]) campos.current[l.numero] = l.erros[0].campo;
  if (total === 0 && linhas.length === 0) return null;
  return (
    <section aria-label={clientes ? "Para ver" : "Corrigir linhas"} className="flex flex-col gap-3 rounded-[28px] bg-surface p-5 md:hidden max-md:order-3">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="m-0 text-body font-semibold">{clientes ? `Para ver · ${total}` : `Corrigir ${total === 1 ? "1 linha" : `${total} linhas`}`}</h3>
        <span className="text-caption text-ink-muted">{c.prontas === 1 ? "1 já pronta" : `${c.prontas} já prontas`}</span>
      </div>
      {consultas.some((q) => q.isPending) && <p className="m-0 text-caption text-ink-muted">Carregando as linhas…</p>}
      {linhas.map((l) => (
        <LinhaNoCelular key={l.numero} imp={imp} linha={l} campoDoErro={campos.current[l.numero]} />
      ))}
    </section>
  );
}

/** As linhas prontas no celular, fechadas até a pessoa querer ver ou editar alguma. */
function ProntasNoCelular({ imp }: { imp: Importacao }) {
  const [aberta, setAberta] = useState(false);
  const colunas = COLUNAS_DA_CONFERENCIA[imp.tipo];
  const prontas = useQuery({ queryKey: ["importacao", "linhas", imp.id, "celular", "pronta"], queryFn: () => importacao.linhas(imp.id, "pronta"), enabled: aberta, placeholderData: keepPreviousData });
  if (imp.contagens.prontas === 0) return null;
  return (
    <section aria-label="Linhas prontas" className="flex flex-col gap-3 rounded-[28px] bg-surface p-5 md:hidden max-md:order-5">
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="m-0 text-body font-semibold">{`Prontas · ${imp.contagens.prontas}`}</h3>
        <button type="button" className="min-h-[44px] text-caption text-ink underline" aria-expanded={aberta} onClick={() => setAberta((x) => !x)}>
          {aberta ? "Esconder" : "Ver e editar"}
        </button>
      </div>
      {aberta && prontas.isPending && <p className="m-0 text-caption text-ink-muted">Carregando as linhas…</p>}
      {aberta &&
        (prontas.data ?? []).filter((l) => l.status !== "ignorada").slice(0, 200).map((l) => (
          <div key={l.numero} className="flex flex-col gap-1">
            <span className="text-caption text-ink-muted">{[valorDaCelula(l.dados, colunas[0]!.campos), valorDaCelula(l.dados, colunas[1]!.campos)].filter(Boolean).join(" · ")}</span>
            <LinhaNoCelular imp={imp} linha={l} />
          </div>
        ))}
    </section>
  );
}

/** "3 · Conferir": os filtros e as linhas que a API devolve. A tela não conta nem decide status de linha. */
export function ConferenciaDeLinhas({ imp, podeCorrigir }: { imp: Importacao; podeCorrigir: boolean }) {
  const [filtro, setFiltro] = useState<FiltroDeLinhas | null>(null);
  const [abertas, setAbertas] = useState<number[]>([]);
  const padrao: FiltroDeLinhas = imp.contagens.com_erro > 0 ? "com_erro" : imp.contagens.ja_cadastrados > 0 ? "ja_cadastrado" : "todas";
  const ativo = filtro ?? padrao;
  const c = imp.contagens;
  // A chave só muda com o filtro: corrigir uma linha atualiza as contagens, mas não refaz a tabela (nada de "Carregando…" nem foco perdido).
  const linhas = useQuery({
    queryKey: ["importacao", "linhas", imp.id, ativo],
    queryFn: () => importacao.linhas(imp.id, ativo === "todas" ? undefined : ativo),
    placeholderData: keepPreviousData,
  });
  const colunas = COLUNAS_DA_CONFERENCIA[imp.tipo];
  const mostradas = (linhas.data ?? []).filter((l) => l.status !== "ignorada").slice(0, 200);
  const cliente = useQueryClient();
  const [excluindo, setExcluindo] = useState<LinhaDaImportacao | null>(null);
  // A linha sai da tabela na hora (sem refazer a consulta); contagens e resumo recarregam, e as repetidas que dependiam dela se atualizam como depois de uma correção.
  const excluir = useMutation({
    mutationFn: (numero: number) => importacao.ignorar(imp.id, numero),
    onSuccess: async (_, numero) => {
      removerLinha(cliente, imp.id, numero);
      setAbertas((x) => x.filter((n) => n !== numero));
      setExcluindo(null);
      await cliente.invalidateQueries({ queryKey: ["importacao"], predicate: (q) => q.queryKey[1] !== "linhas" });
      void atualizarLinhasEmSegundoPlano(cliente, imp.id);
    },
  });

  function celula(l: LinhaDaImportacao, col: (typeof colunas)[number]) {
    const editavel = podeCorrigir && linhaEditavel(l);
    const erro = l.status === "com_erro" ? l.erros.find((e) => col.campos.includes(e.campo)) : undefined;
    if (editavel && col.campos.length === 1) return <CampoDaLinha imp={imp} linha={l} campo={col.campos[0]!} largura={col.largura ?? 112} rotulo={`Corrigir ${rotuloDoCampo(col.campos[0]!)} da linha ${l.numero}`} />;
    if (editavel && erro) return <CampoDaLinha imp={imp} linha={l} campo={erro.campo} largura={col.largura ?? 112} rotulo={`Corrigir ${rotuloDoCampo(erro.campo)} da linha ${l.numero}`} />;
    return <span className={`${col.mono ? "wl-mono" : ""} ${col.titulo === "Ano" ? "whitespace-nowrap" : ""} ${erro ? "rounded-sm bg-critical-soft px-1.5 py-0.5 text-critical-ink" : ""}`}>{valorDaCelula(l.dados, col.campos) || "—"}</span>;
  }

  const alternar = (n: number) => setAbertas((x) => (x.includes(n) ? x.filter((y) => y !== n) : [...x, n]));

  return (
    <EstadoDasLinhas>
      <PedirExclusao.Provider value={setExcluindo}>
      {podeCorrigir && <CorrigirNoCelular imp={imp} />}
      {podeCorrigir && <ProntasNoCelular imp={imp} />}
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
                  <th className="rounded-l-md px-2 py-2.5 font-normal">Linha</th>
                  {colunas.map((col) => (
                    <th key={col.titulo} className="px-2 py-2.5 font-normal">
                      {col.titulo}
                    </th>
                  ))}
                  <th className="rounded-r-md px-2 py-2.5 font-normal">Situação</th>
                </tr>
              </thead>
              <tbody>
                {mostradas.map((l) => {
                  const aberta = abertas.includes(l.numero);
                  return (
                    <Fragment key={l.numero}>
                      <tr className={`border-b border-line ${l.status === "com_erro" ? "bg-critical-soft/40" : l.status === "ja_cadastrado" || l.avisos.length > 0 ? "bg-warning-soft/40" : ""}`}>
                        <td className="wl-mono px-2 py-2.5">{l.numero}</td>
                        {colunas.map((col) => (
                          <td key={col.titulo} className="px-2 py-2.5">
                            {celula(l, col)}
                          </td>
                        ))}
                        <td className="min-w-[148px] px-2 py-2.5">
                          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                            <span className="inline-block max-w-[156px] align-middle [&_.wl-badge]:h-auto [&_.wl-badge]:min-h-[26px] [&_.wl-badge]:rounded-[14px] [&_.wl-badge]:py-1 [&_.wl-badge]:whitespace-normal">
                              <StatusBadge tom={tomDaLinha(l)}>{l.situacao}</StatusBadge>
                            </span>
                            <EstadoDaLinha numero={l.numero} />
                            {podeCorrigir && linhaEditavel(l) && (
                              <>
                                {/* "pronto · Editar · Excluir": o primeiro ponto só vale na leitura; Editar e Excluir ficam juntos, na linha de baixo se faltar largura. */}
                                <span aria-hidden="true" className="hidden">
                                  ·
                                </span>
                                <span className="inline-flex items-center gap-2 whitespace-nowrap">
                                  <button type="button" className="text-caption text-ink underline" aria-expanded={aberta} aria-label={`${aberta ? "Fechar" : "Editar"} todos os campos da linha ${l.numero}`} onClick={() => alternar(l.numero)}>
                                    {aberta ? "Fechar" : "Editar"}
                                  </button>
                                  <span aria-hidden="true" className="text-caption text-ink-muted">
                                    ·
                                  </span>
                                  <button type="button" className="text-caption text-ink underline" aria-label={`Excluir a linha ${l.numero} da importação`} onClick={() => setExcluindo(l)}>
                                    Excluir
                                  </button>
                                </span>
                              </>
                            )}
                          </div>
                        </td>
                      </tr>
                      {aberta && podeCorrigir && linhaEditavel(l) && (
                        <tr className="border-b border-line bg-surface-sunken/60">
                          <td colSpan={colunas.length + 2} className="px-3 py-3 whitespace-normal">
                            <PainelDaLinha imp={imp} linha={l} />
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {linhas.data && linhas.data.length > mostradas.length && <p className="m-0 text-caption text-ink-muted">{`Mostrando as primeiras ${mostradas.length} de ${linhas.data.length} linhas. Use os filtros para ver as outras.`}</p>}
        {podeCorrigir && <p className="m-0 text-caption text-ink-muted">Edite qualquer célula direto na tabela. A linha é conferida de novo quando você para de digitar. “Editar” abre todos os campos da linha.</p>}
        {imp.tipo === "veiculos" && <p className="m-0 text-caption text-ink-muted">Placa ou chassi que já existe na frota é tratado como erro: veículo não se atualiza por planilha, para não mexer em locações em andamento.</p>}
      </section>
      </PedirExclusao.Provider>
      <Dialogo
        aberto={excluindo !== null}
        aoFechar={() => {
          excluir.reset();
          setExcluindo(null);
        }}
        titulo={excluindo ? `Excluir a linha ${excluindo.numero} da importação?` : "Excluir a linha da importação?"}
        descricao="Ela não entra no cadastro e não volta para esta importação."
        acoes={
          <>
            <Button
              variante="quieto"
              onClick={() => {
                excluir.reset();
                setExcluindo(null);
              }}
            >
              Voltar
            </Button>
            <Button variante="critico" disabled={excluir.isPending} onClick={() => excluindo && excluir.mutate(excluindo.numero)}>
              {excluir.isPending ? "Excluindo…" : "Excluir"}
            </Button>
          </>
        }
      >
        {excluir.isError && (
          <p role="alert" className="m-0 text-caption text-critical-ink">
            {mensagemDoErro(excluir.error)}
          </p>
        )}
      </Dialogo>
    </EstadoDasLinhas>
  );
}
