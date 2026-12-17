"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderGit2, GitCommitHorizontal, Images, List, ListChecks, Plus, RefreshCw, Settings, SquareKanban } from "lucide-react";
import Link from "next/link";
import { useEffect, useState, type DragEvent } from "react";
import { Aviso, Button, Icone, ProgressBar, SearchField, SegmentedControl, SelectField, StatusBadge, type TomStatus } from "@/design-system";
import { demandas as api, type EstadoDoGit, type QuadroDeDemandas as Quadro, type ResumoDaDemanda, type StatusDeDemanda, type VersaoDoApp } from "@/lib/api";
import {
  dataDaVersao,
  daVersao,
  dicaDaColuna,
  escolhaDaUrl,
  filtrarDemandas,
  filtroDaUrl,
  haQuanto,
  moverNoQuadro,
  percentualEntregue,
  plural,
  porColuna,
  progressoDaVersao,
  recebeDemanda,
  rotuloDe,
  visaoDaUrl,
  type EscolhaDeVersao,
} from "@/lib/demandas";
import { mensagemDoErro } from "@/lib/erros";
import { useFiltrosNaUrl } from "@/lib/filtros-url";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { EtiquetasDaDemanda, LinhaDaBranch } from "./pecas";

// Demandas do Giro (PLT-24 a PLT-28, T-543). Contrato: docs/api/plataforma.md, "Demandas do Giro".
// Duas visões dos mesmos dados: Kanban (as cinco colunas, como `.board` de Plat-Demanda-Detalhe) e Lista (versões do
// app e backlog). A página de cada demanda é `/demandas/{codigo}`; versões e GitHub se ajustam em `/demandas/configuracoes`.

export const CHAVE_DAS_DEMANDAS = ["plataforma", "demandas"] as const;

const TOM_DO_STATUS: Record<string, TomStatus> = { ideias: "neutro", priorizado: "superficie", em_andamento: "info", em_revisao: "atencao", entregue: "sucesso", cancelada: "superficie" };
export const TOM_DA_VERSAO: Record<string, TomStatus> = { em_desenvolvimento: "info", planejada: "neutro", lancada: "sucesso", cancelada: "superficie" };

export function QuadroDeDemandas() {
  const { eu } = useSessaoDoPainel();
  const cliente = useQueryClient();
  const { valor, definir } = useFiltrosNaUrl();
  const visao = visaoDaUrl(valor("visao"));
  const filtro = filtroDaUrl(valor("responsavel"));
  const [busca, setBusca] = useState("");
  const [aviso, setAviso] = useState<string | null>(null);

  // O Beat lê o GitHub a cada 2 minutos; o quadro aberto acompanha sem recarregar a página.
  const consulta = useQuery({ queryKey: CHAVE_DAS_DEMANDAS, queryFn: () => api.quadro(), refetchInterval: 60_000 });
  const d = consulta.data;

  useEffect(() => {
    if (!aviso) return;
    const t = setTimeout(() => setAviso(null), 5000);
    return () => clearTimeout(t);
  }, [aviso]);

  const atualizar = (mensagem: string) => {
    setAviso(mensagem);
    void cliente.invalidateQueries({ queryKey: CHAVE_DAS_DEMANDAS });
  };

  const criarRapido = useMutation({
    mutationFn: (corpo: { titulo: string; versao_id: number | null; status?: StatusDeDemanda }) => api.criar(corpo),
    onSuccess: (r) => atualizar(r.mensagem),
  });

  // No kanban a demanda muda de coluna na hora; se a API recusar, volta.
  const mover = useMutation({
    mutationFn: ({ codigo, status }: { id: number; codigo: string; status: StatusDeDemanda }) => api.editar(codigo, { status }),
    onMutate: async ({ id, status }) => {
      await cliente.cancelQueries({ queryKey: CHAVE_DAS_DEMANDAS });
      const antes = cliente.getQueryData<Quadro>(CHAVE_DAS_DEMANDAS);
      if (antes) cliente.setQueryData<Quadro>(CHAVE_DAS_DEMANDAS, { ...antes, demandas: moverNoQuadro(antes.demandas, id, status) });
      return { antes };
    },
    onError: (erro, _v, ctx) => {
      if (ctx?.antes) cliente.setQueryData(CHAVE_DAS_DEMANDAS, ctx.antes);
      setAviso(mensagemDoErro(erro));
    },
    onSettled: () => void cliente.invalidateQueries({ queryKey: CHAVE_DAS_DEMANDAS }),
  });

  const sincronizar = useMutation({ mutationFn: () => api.sincronizar(), onSuccess: (r) => atualizar(r.mensagem), onError: (erro) => setAviso(mensagemDoErro(erro)) });

  const lista = d ? filtrarDemandas(d.demandas, filtro, eu.id, busca) : [];
  const escolha = d ? escolhaDaUrl(valor("versao"), d.versoes) : "todas";
  const novaNaVersao = d && visao === "kanban" && typeof escolha === "number" && recebeDemanda(d.versoes.find((v) => v.id === escolha)) ? `?versao=${escolha}` : "";
  const atual = d?.versoes.find((v) => v.status === "em_desenvolvimento");

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end gap-x-4 gap-y-3">
        <div className="w-full min-w-0 md:w-auto md:flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h1 className="text-title md:text-display">Demandas do Giro</h1>
            {atual && (
              <StatusBadge tom="info" ponto>
                Versão {atual.numero} em desenvolvimento
              </StatusBadge>
            )}
          </div>
          <p className="mt-1.5 mb-0 text-body text-ink-muted">O que a equipe vai construir, em que pé está e o que o GitHub já mostra</p>
        </div>
        <SegmentedControl
          rotulo="Visão"
          valor={visao}
          aoMudar={(v) => definir({ visao: v === "kanban" ? null : v })}
          opcoes={[
            { valor: "kanban", rotulo: <span className="inline-flex items-center gap-1.5"><Icone de={SquareKanban} /> Kanban</span> },
            { valor: "lista", rotulo: <span className="inline-flex items-center gap-1.5"><Icone de={List} /> Lista</span> },
          ]}
        />
        <Link href="/demandas/configuracoes" className="wl-btn no-underline">
          <Icone de={Settings} /> Configurar
        </Link>
        <Link href={`/demandas/nova${novaNaVersao}`} className="wl-btn wl-btn--solid no-underline">
          <Icone de={Plus} /> Nova demanda
        </Link>
      </header>

      {aviso && <Aviso tom="info">{aviso}</Aviso>}

      {consulta.isError && (
        <p role="alert" className="text-body">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando as demandas…
        </p>
      )}

      {d && (
        <>
          <FaixaDoRepositorio git={d.git} ocupado={sincronizar.isPending} aoSincronizar={() => sincronizar.mutate()} />

          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[220px] flex-1">
              <SearchField cheio atalho={false} placeholder="Buscar por título, código ou branch" value={busca} onChange={(e) => setBusca(e.target.value)} />
            </div>
            <div className="w-full md:w-[240px]">
              <SelectField
                cheio
                rotulo="Responsável"
                rotuloOculto
                opcoes={[{ valor: "todas", rotulo: "Todos os responsáveis" }, { valor: "minhas", rotulo: "Só as minhas" }, { valor: "sem", rotulo: "Sem responsável" }, ...d.opcoes.pessoas.map((p) => ({ valor: String(p.id), rotulo: p.nome }))]}
                value={filtro}
                onChange={(e) => definir({ responsavel: e.target.value === "todas" ? null : e.target.value })}
              />
            </div>
            {visao === "kanban" && (
              <div className="w-full md:w-[240px]">
                <SelectField
                  cheio
                  rotulo="Versão"
                  rotuloOculto
                  opcoes={[{ valor: "todas", rotulo: "Todas as versões" }, ...d.versoes.map((v) => ({ valor: String(v.id), rotulo: `${v.numero} · ${rotuloDe(d.opcoes.status_versao, v.status)}` })), { valor: "backlog", rotulo: "Backlog (sem versão)" }]}
                  value={String(escolha)}
                  onChange={(e) => definir({ versao: e.target.value === "todas" ? null : e.target.value })}
                />
              </div>
            )}
          </div>

          {visao === "kanban" ? (
            <VisaoDeKanban
              dados={d}
              escolha={escolha}
              demandas={lista}
              aoMover={(dem, status) => mover.mutate({ id: dem.id, codigo: dem.codigo, status })}
              aoCriar={(titulo, versaoId, status) => criarRapido.mutateAsync({ titulo, versao_id: versaoId, status })}
            />
          ) : (
            <VisaoDeLista dados={d} demandas={lista} aoCriar={(titulo, versaoId) => criarRapido.mutateAsync({ titulo, versao_id: versaoId })} />
          )}
        </>
      )}
    </div>
  );
}

// --- Repositório ---

/** O repositório ligado, a última leitura e o botão para ler agora (PLT-28). Desligada, diz como ligar. */
function FaixaDoRepositorio({ git, ocupado, aoSincronizar }: { git: EstadoDoGit; ocupado: boolean; aoSincronizar: () => void }) {
  const [agora, setAgora] = useState(() => new Date());
  useEffect(() => {
    const t = setInterval(() => setAgora(new Date()), 30_000);
    return () => clearInterval(t);
  }, []);
  if (!git.ligada) {
    return (
      <section className="flex flex-wrap items-center gap-3 rounded-md bg-surface-sunken px-4 py-3 text-body" aria-label="Repositório">
        <Icone de={FolderGit2} />
        <span className="min-w-0 flex-1 text-ink-muted">GitHub desligado. Ligue o repositório para as demandas andarem sozinhas com as branches e os PRs.</span>
        <Link href="/demandas/configuracoes#github" className="wl-btn wl-btn--sm no-underline">
          Ligar o GitHub
        </Link>
      </section>
    );
  }
  const leitura = git.sincronizado_em ? `lido ${haQuanto(git.sincronizado_em, agora)}` : "ainda não lido";
  return (
    <section className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-md bg-surface px-4 py-3" aria-label="Repositório">
      <Icone de={FolderGit2} />
      <a href={git.url} target="_blank" rel="noreferrer" className="font-mono text-[14px] font-medium">
        {git.repositorio}
      </a>
      <span className="text-caption text-ink-muted">
        entrega na <span className="font-mono">{git.branch_de_entrega}</span> · {leitura}
        {!git.com_token && " · sem token, a leitura automática é a cada 10 min"}
      </span>
      {git.erro && (
        <StatusBadge compacto tom="critico">
          {git.erro}
        </StatusBadge>
      )}
      <span className="flex-1" />
      <Button compacto variante="quieto" icone={<Icone de={RefreshCw} className={ocupado ? "animate-spin" : undefined} />} onClick={aoSincronizar} disabled={ocupado}>
        Sincronizar agora
      </Button>
    </section>
  );
}

// --- Peças ---

function Iniciais({ d }: { d: ResumoDaDemanda }) {
  if (!d.responsavel) return <span className="ml-auto text-[12px] text-ink-muted">Ninguém</span>;
  return (
    <span title={d.responsavel.nome} className="ml-auto grid size-6 shrink-0 place-items-center rounded-full bg-solid text-[11px] font-semibold text-on-solid">
      {d.responsavel.iniciais}
    </span>
  );
}

/** Rodapé do cartão: commits, critérios feitos e quem é o responsável. */
function Rodape({ d }: { d: ResumoDaDemanda }) {
  return (
    <span className="flex items-center gap-2.5 text-[12px] text-ink-muted">
      {d.commits > 0 && (
        <span className="inline-flex items-center gap-1" title="Commits">
          <Icone de={GitCommitHorizontal} className="size-3.5" />
          {d.commits}
        </span>
      )}
      {d.imagens > 0 && (
        <span className="inline-flex items-center gap-1" title="Imagens de referência">
          <Icone de={Images} className="size-3.5" />
          {d.imagens}
        </span>
      )}
      {d.criterios.total > 0 && (
        <span className="inline-flex items-center gap-1" title="Critérios de aceite">
          <Icone de={ListChecks} className="size-3.5" />
          {d.criterios.feitos}/{d.criterios.total}
        </span>
      )}
      {d.pontos !== null && <span title="Pontos">{plural(d.pontos, "ponto", "pontos")}</span>}
      <Iniciais d={d} />
    </span>
  );
}

/** Campo de criação rápida: digite o título e Enter. Fica aberto para a próxima; Esc fecha. */
function CriarRapido({ rotulo, aoCriar }: { rotulo: string; aoCriar: (titulo: string) => Promise<unknown> }) {
  const [aberto, setAberto] = useState(false);
  const [titulo, setTitulo] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  if (!aberto) {
    return (
      <button type="button" onClick={() => setAberto(true)} className="flex w-full items-center gap-2 rounded-sm px-3 py-2 text-left text-body text-ink-muted hover:bg-surface">
        <Icone de={Plus} /> {rotulo}
      </button>
    );
  }
  return (
    <form
      className="flex flex-col gap-1"
      onSubmit={async (e) => {
        e.preventDefault();
        if (!titulo.trim() || enviando) return;
        setEnviando(true);
        try {
          await aoCriar(titulo.trim());
          setTitulo("");
          setErro(null);
        } catch (falha) {
          setErro(mensagemDoErro(falha));
        } finally {
          setEnviando(false);
        }
      }}
    >
      <input
        className="wl-input w-full"
        autoFocus
        aria-label="Título da nova demanda"
        placeholder="O que precisa mudar? Enter cria, Esc fecha"
        value={titulo}
        maxLength={150}
        readOnly={enviando}
        onChange={(e) => setTitulo(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            setAberto(false);
            setTitulo("");
          }
        }}
        onBlur={() => !titulo && setAberto(false)}
      />
      {erro && <span className="text-caption text-critical-ink">{erro}</span>}
    </form>
  );
}

// --- Kanban ---

function CartaoDaDemanda({ d, dados }: { d: ResumoDaDemanda; dados: Quadro }) {
  return (
    <li>
      <Link
        href={`/demandas/${d.codigo}`}
        draggable
        onDragStart={(e) => {
          e.dataTransfer.setData("text/plain", String(d.id));
          e.dataTransfer.effectAllowed = "move";
        }}
        className="flex cursor-grab flex-col gap-2 rounded-[18px] bg-surface p-3.5 text-ink no-underline shadow-[0_1px_0_var(--line)] hover:text-ink hover:shadow-[inset_0_0_0_2px_var(--ink)] active:cursor-grabbing"
      >
        <span className="font-mono text-[12px] text-ink-muted">{d.codigo}</span>
        <b className="text-[15px] leading-5 font-semibold">{d.titulo}</b>
        <EtiquetasDaDemanda d={d} opcoes={dados.opcoes} />
        {d.git.branch && <LinhaDaBranch branch={d.git.branch} pr={d.git.pr_numero} />}
        <Rodape d={d} />
      </Link>
    </li>
  );
}

function VisaoDeKanban({
  dados,
  escolha,
  demandas,
  aoMover,
  aoCriar,
}: {
  dados: Quadro;
  escolha: EscolhaDeVersao;
  demandas: ResumoDaDemanda[];
  aoMover: (d: ResumoDaDemanda, status: StatusDeDemanda) => void;
  aoCriar: (titulo: string, versaoId: number | null, status: StatusDeDemanda) => Promise<unknown>;
}) {
  const [sobre, setSobre] = useState<string | null>(null);
  const versao = typeof escolha === "number" ? (dados.versoes.find((v) => v.id === escolha) ?? null) : null;
  const versaoId = versao?.id ?? null;
  const recebe = escolha === "todas" || recebeDemanda(versao);
  const colunas = porColuna(daVersao(demandas, escolha), dados.opcoes.colunas);

  const soltar = (e: DragEvent<HTMLElement>, coluna: string) => {
    e.preventDefault();
    setSobre(null);
    const id = Number(e.dataTransfer.getData("text/plain"));
    const demanda = dados.demandas.find((x) => x.id === id);
    if (demanda && demanda.status !== coluna) aoMover(demanda, coluna as StatusDeDemanda);
  };

  return (
    <div className="flex flex-col gap-3">
      {versao && (
        <p className="m-0 text-caption text-ink-muted">
          {[`Versão ${versao.numero}`, dataDaVersao(versao), progressoDaVersao(versao.totais), versao.objetivo].filter(Boolean).join(" · ")}
        </p>
      )}
      <div className="-mx-4 overflow-x-auto px-4 md:mx-0 md:px-0">
        <div className="grid grid-cols-[repeat(5,minmax(190px,1fr))] items-start gap-3">
          {dados.opcoes.colunas.map((coluna) => {
            const lista = colunas[coluna] ?? [];
            const dica = dicaDaColuna(coluna, dados.git);
            return (
              <section
                key={coluna}
                aria-label={rotuloDe(dados.opcoes.status, coluna)}
                onDragOver={(e) => {
                  e.preventDefault();
                  e.dataTransfer.dropEffect = "move";
                  setSobre(coluna);
                }}
                onDragLeave={() => setSobre((atual) => (atual === coluna ? null : atual))}
                onDrop={(e) => soltar(e, coluna)}
                className={`flex min-h-[320px] min-w-0 flex-col gap-2.5 rounded-lg bg-surface-sunken p-3 transition-shadow ${sobre === coluna ? "ring-2 ring-focus" : ""}`}
              >
                <h3 className="mx-1 my-0.5 flex items-center gap-2 text-[15px] font-semibold">
                  {rotuloDe(dados.opcoes.status, coluna)}
                  <span className="wl-count ml-auto bg-surface">{lista.length}</span>
                </h3>
                {dica && <p className="mx-1 my-0 text-[12px] leading-4 text-ink-muted">{dica}</p>}
                <ul className="m-0 flex list-none flex-col gap-2.5 p-0">
                  {lista.map((d) => (
                    <CartaoDaDemanda key={d.id} d={d} dados={dados} />
                  ))}
                </ul>
                {recebe && <CriarRapido rotulo="Criar" aoCriar={(titulo) => aoCriar(titulo, versaoId, coluna as StatusDeDemanda)} />}
              </section>
            );
          })}
        </div>
      </div>
      <p className="m-0 text-caption text-ink-muted">Arraste os cartões entre as colunas. No celular, abra a demanda e troque a coluna.</p>
    </div>
  );
}

// --- Lista ---

function LinhaDaDemanda({ d, dados }: { d: ResumoDaDemanda; dados: Quadro }) {
  const encerrada = d.status === "entregue" || d.status === "cancelada";
  return (
    <li>
      <Link href={`/demandas/${d.codigo}`} className="flex w-full flex-wrap items-center gap-x-3 gap-y-2 rounded-sm px-3 py-2.5 text-ink no-underline hover:bg-surface-sunken hover:text-ink md:flex-nowrap">
        <span className="flex w-full min-w-0 items-start gap-3 md:w-auto md:flex-1 md:items-center">
          <span className="shrink-0 whitespace-nowrap font-mono text-caption leading-[22px] text-ink-muted">{d.codigo}</span>
          <span className={`min-w-0 flex-1 text-body md:truncate ${encerrada ? "text-ink-muted" : ""}`}>{d.titulo}</span>
        </span>
        <span className="flex shrink-0 flex-wrap items-center gap-2">
          {d.git.branch && <span className="hidden max-w-[220px] md:flex"><LinhaDaBranch branch={d.git.branch} pr={d.git.pr_numero} /></span>}
          <EtiquetasDaDemanda d={d} opcoes={dados.opcoes} />
          <StatusBadge compacto ponto tom={TOM_DO_STATUS[d.status]}>
            {rotuloDe(dados.opcoes.status, d.status)}
          </StatusBadge>
          <Iniciais d={d} />
        </span>
      </Link>
    </li>
  );
}

function SecaoDaVersao({ versao, dados, demandas, aoCriar }: { versao: VersaoDoApp | null; dados: Quadro; demandas: ResumoDaDemanda[]; aoCriar: (titulo: string, versaoId: number | null) => Promise<unknown> }) {
  const totais = versao ? versao.totais : dados.backlog;
  const titulo = versao ? `Versão ${versao.numero}` : "Backlog";
  return (
    <section className="wl-panel flex flex-col gap-3" aria-label={titulo}>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <h2 className="wl-panel__title m-0 whitespace-nowrap">{titulo}</h2>
          {versao && (
            <StatusBadge compacto tom={TOM_DA_VERSAO[versao.status]}>
              {rotuloDe(dados.opcoes.status_versao, versao.status)}
            </StatusBadge>
          )}
          <span className="text-caption text-ink-muted">{versao ? [dataDaVersao(versao), progressoDaVersao(totais)].filter(Boolean).join(" · ") : `${plural(totais.demandas, "demanda", "demandas")} sem versão`}</span>
        </div>
        {versao?.objetivo && <p className="mt-1 mb-0 text-caption text-ink-muted">{versao.objetivo}</p>}
      </div>
      {versao && totais.demandas > 0 && <ProgressBar rotulo={`Progresso da versão ${versao.numero}`} valor={percentualEntregue(totais)} />}
      {demandas.length === 0 ? (
        <p className="m-0 px-3 py-2 text-body text-ink-muted">{versao ? "Nenhuma demanda nesta versão." : "O backlog está vazio."}</p>
      ) : (
        <ul className="m-0 flex list-none flex-col gap-1 p-0">
          {demandas.map((d) => (
            <LinhaDaDemanda key={d.id} d={d} dados={dados} />
          ))}
        </ul>
      )}
      {recebeDemanda(versao) && <CriarRapido rotulo="Criar demanda" aoCriar={(titulo) => aoCriar(titulo, versao?.id ?? null)} />}
    </section>
  );
}

function VisaoDeLista({ dados, demandas, aoCriar }: { dados: Quadro; demandas: ResumoDaDemanda[]; aoCriar: (titulo: string, versaoId: number | null) => Promise<unknown> }) {
  const abertas = dados.versoes.filter((v) => v.status !== "lancada");
  const lancadas = dados.versoes.filter((v) => v.status === "lancada");
  return (
    <div className="flex flex-col gap-4">
      {abertas.length === 0 && (
        <Aviso tom="info">
          Nenhuma versão planejada. <Link href="/demandas/configuracoes">Crie a próxima versão do app</Link> para organizar as demandas.
        </Aviso>
      )}
      {abertas.map((v) => (
        <SecaoDaVersao key={v.id} versao={v} dados={dados} demandas={daVersao(demandas, v.id)} aoCriar={aoCriar} />
      ))}
      <SecaoDaVersao versao={null} dados={dados} demandas={daVersao(demandas, "backlog")} aoCriar={aoCriar} />
      {lancadas.length > 0 && (
        <details className="flex flex-col gap-4">
          <summary className="cursor-pointer text-body text-ink-muted">Versões lançadas ({lancadas.length})</summary>
          <div className="mt-4 flex flex-col gap-4">
            {lancadas.map((v) => (
              <SecaoDaVersao key={v.id} versao={v} dados={dados} demandas={daVersao(demandas, v.id)} aoCriar={aoCriar} />
            ))}
          </div>
        </details>
      )}
    </div>
  );
}
