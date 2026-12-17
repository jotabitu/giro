"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderGit2, Pencil } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Aviso, Button, Icone, StatusBadge, type TomStatus } from "@/design-system";
import { demandas as api, type CriterioDaDemanda, type Demanda, type ItemDaLinhaDoTempo, type OpcoesDasDemandas, type StatusDeDemanda } from "@/lib/api";
import { haQuanto, rotuloDe } from "@/lib/demandas";
import { mensagemDoErro } from "@/lib/erros";
import { dataCurta } from "@/lib/formatos";
import { Confirmar } from "./DialogoDaVersao";
import { ImagensDaDemanda } from "./ImagensDaDemanda";
import { BranchParaCopiar, corpoDoFormulario, FormularioDaDemanda, type FormularioDeDemanda } from "./FormularioDaDemanda";
import { BranchDoGitHub, CaixaDoCriterio, ChaveValor, EtiquetasDaDemanda, ItemDaLinhaDoTempo as Item, LinhaDoPr, LinhaDoTempo, Rotulo } from "./pecas";
import { CHAVE_DAS_DEMANDAS } from "./QuadroDeDemandas";

// Página da demanda (Plat-Demanda-Detalhe, PLT-24 a PLT-28): detalhes, critérios, comentários, o painel Git com os
// commits e as mudanças de coluna, e a organização. A coluna muda pelo seletor do topo; o GitHub também move (PLT-28).
// O Git fica no alto da coluna da direita e, no celular, logo abaixo do título, antes dos detalhes.

const TOM_DO_STATUS: Record<string, TomStatus> = { ideias: "neutro", priorizado: "superficie", em_andamento: "info", em_revisao: "atencao", entregue: "sucesso", cancelada: "superficie" };

export function DetalheDaDemanda({ codigo, imagensQueFalharam = 0 }: { codigo: string; imagensQueFalharam?: number }) {
  const cliente = useQueryClient();
  const chave = [...CHAVE_DAS_DEMANDAS, codigo];
  const [aviso, setAviso] = useState<string | null>(imagensQueFalharam ? `Demanda criada, mas ${imagensQueFalharam === 1 ? "1 imagem não foi enviada" : `${imagensQueFalharam} imagens não foram enviadas`}. Adicione de novo nos detalhes.` : null);
  const [editando, setEditando] = useState(false);
  const [cancelando, setCancelando] = useState(false);

  const consulta = useQuery({ queryKey: chave, queryFn: () => api.ler(codigo), refetchInterval: 60_000 });
  const opcoes = useQuery({ queryKey: [...CHAVE_DAS_DEMANDAS, "opcoes"], queryFn: () => api.opcoes() });
  const d = consulta.data;

  useEffect(() => {
    if (!aviso) return;
    const t = setTimeout(() => setAviso(null), 5000);
    return () => clearTimeout(t);
  }, [aviso]);

  const recarregar = () => {
    void cliente.invalidateQueries({ queryKey: CHAVE_DAS_DEMANDAS });
  };

  const editar = useMutation({
    mutationFn: (corpo: Parameters<typeof api.editar>[1]) => api.editar(codigo, corpo),
    onSuccess: (r) => {
      setAviso(r.mensagem);
      setEditando(false);
      setCancelando(false);
      recarregar();
    },
    onError: (erro) => {
      setCancelando(false);
      setAviso(mensagemDoErro(erro));
    },
  });

  if (consulta.isError) {
    return (
      <p role="alert" className="text-body">
        {mensagemDoErro(consulta.error)}
      </p>
    );
  }
  if (!d || !opcoes.data) {
    return (
      <p className="text-body text-ink-muted" aria-busy="true">
        Carregando a demanda…
      </p>
    );
  }

  if (editando) {
    return (
      <EdicaoDaDemanda
        d={d}
        opcoes={opcoes.data}
        ocupado={editar.isPending}
        erro={editar.error}
        aoCancelar={() => setEditando(false)}
        aoEnviar={(f) => editar.mutate(soOQueMudou(d, corpoDoFormulario(f)))}
        aoMudarImagens={(m) => (m && setAviso(m), recarregar())}
      />
    );
  }

  const cancelada = d.status === "cancelada";
  const o = opcoes.data;
  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end gap-4">
        <div className="min-w-0 md:flex-1">
          <div className="text-[14px] text-ink-muted">
            <Link href="/demandas" className="text-ink-muted">
              Demandas do Giro
            </Link>{" "}
            / <span className="font-mono text-[13px]">{d.codigo}</span>
          </div>
          <h1 className="mt-1.5 mb-0 text-[28px] leading-[34px] font-semibold tracking-[-0.02em] md:text-[36px] md:leading-[42px]">{d.titulo}</h1>
          <div className="mt-2.5">
            <EtiquetasDaDemanda d={d} opcoes={o} comMedia comArea />
          </div>
        </div>
        <div className="flex w-full flex-wrap items-end gap-2 md:w-auto">
          {cancelada ? (
            <>
              <StatusBadge tom="superficie">Cancelada</StatusBadge>
              <Button variante="solido" disabled={editar.isPending} onClick={() => editar.mutate({ status: "ideias" })}>
                Reabrir em Ideias
              </Button>
            </>
          ) : (
            <>
              <label className="wl-field w-full md:w-[200px]">
                <span className="wl-field__label">Coluna</span>
                <select className="wl-input" value={d.status} disabled={editar.isPending} onChange={(e) => editar.mutate({ status: e.target.value as StatusDeDemanda })}>
                  {o.colunas.map((c) => (
                    <option key={c} value={c}>
                      {rotuloDe(o.status, c)}
                    </option>
                  ))}
                </select>
              </label>
              <Button icone={<Icone de={Pencil} />} onClick={() => setEditando(true)}>
                Editar
              </Button>
            </>
          )}
        </div>
      </header>

      {aviso && <Aviso tom="info">{aviso}</Aviso>}

      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,1fr)_340px] lg:grid-rows-[auto_1fr]">
        <div className="min-w-0 lg:col-start-2 lg:row-start-1">
          <PainelGit d={d} opcoes={o} />
        </div>
        <div className="flex min-w-0 flex-col gap-6 lg:col-start-1 lg:row-span-2 lg:row-start-1">
          <section className="wl-panel">
            <h2 className="m-0 mb-2.5 text-[20px] leading-[26px] font-semibold">Detalhes</h2>
            {d.detalhes ? <p className="m-0 whitespace-pre-wrap text-[15px] leading-[23px]">{d.detalhes}</p> : <p className="m-0 text-body text-ink-muted">Sem detalhes. Use Editar para contar o que acontece hoje e como deve ficar.</p>}
            {(!cancelada || d.imagens_de_referencia.length > 0) && (
              <>
                <div className="wl-field__label mt-[18px] mb-2">Imagens de referência{d.imagens_de_referencia.length > 0 && ` · ${d.imagens_de_referencia.length}`}</div>
                <ImagensDaDemanda codigo={d.codigo} imagens={d.imagens_de_referencia} travado={cancelada} aoMudar={(m) => (m && setAviso(m), recarregar())} />
              </>
            )}
            <CriteriosDaDemanda d={d} travado={cancelada || editar.isPending} aoMarcar={(criterios) => editar.mutate({ criterios })} />
          </section>
          <Comentarios d={d} aoComentar={(m) => (setAviso(m), recarregar())} />
        </div>

        <aside className="flex min-w-0 flex-col gap-6 lg:col-start-2 lg:row-start-2">
          <section className="wl-panel">
            <h2 className="m-0 mb-1 text-[20px] leading-[26px] font-semibold">Organização</h2>
            <ChaveValor chave="Responsável">{d.responsavel?.nome ?? "Ninguém ainda"}</ChaveValor>
            <ChaveValor chave="Origem">{d.empresa ? d.empresa.nome : "Interno"}</ChaveValor>
            <ChaveValor chave="Prazo desejado">{d.prazo ? dataCurta(d.prazo) : "Sem prazo"}</ChaveValor>
            <ChaveValor chave="Versão do app">{d.versao ? d.versao.numero : "Backlog"}</ChaveValor>
            {d.pontos !== null && <ChaveValor chave="Pontos">{d.pontos}</ChaveValor>}
            <ChaveValor chave="Criada">
              {dataCurta(d.criado_em)} por {d.criado_por.nome}
            </ChaveValor>
            {d.entregue_em && <ChaveValor chave="Entregue">{dataCurta(d.entregue_em)}</ChaveValor>}
            {!cancelada && (
              <div className="mt-3 flex justify-end">
                <Button compacto variante="quieto" onClick={() => setCancelando(true)}>
                  Cancelar demanda
                </Button>
              </div>
            )}
          </section>
        </aside>
      </div>

      {cancelando && (
        <Confirmar titulo={`Cancelar ${d.codigo}?`} rotulo="Cancelar demanda" critico ocupado={editar.isPending} aoFechar={() => setCancelando(false)} aoConfirmar={() => editar.mutate({ status: "cancelada" })}>
          A demanda sai do quadro e o GitHub não a move mais. Dá para reabrir em Ideias.
        </Confirmar>
      )}
    </div>
  );
}

/** Só o que mudou vai no PATCH: assim a edição não gera evento de coluna à toa (PLT-27). */
function soOQueMudou(d: Demanda, depois: ReturnType<typeof corpoDoFormulario>): Parameters<typeof api.editar>[1] {
  const antes: Record<string, unknown> = {
    titulo: d.titulo,
    detalhes: d.detalhes,
    tipo: d.tipo,
    prioridade: d.prioridade,
    status: d.status,
    area: d.area,
    prazo: d.prazo,
    pontos: d.pontos,
    responsavel_id: d.responsavel?.id ?? null,
    empresa_id: d.empresa?.id ?? null,
    versao_id: d.versao_id,
    criterios: d.criterios,
  };
  const mudou: Record<string, unknown> = {};
  for (const [campo, valor] of Object.entries(depois)) {
    if (JSON.stringify(antes[campo]) !== JSON.stringify(valor)) mudou[campo] = valor;
  }
  return mudou;
}

function EdicaoDaDemanda({ d, opcoes, ocupado, erro, aoCancelar, aoEnviar, aoMudarImagens }: { d: Demanda; opcoes: OpcoesDasDemandas; ocupado: boolean; erro: unknown; aoCancelar: () => void; aoEnviar: (f: FormularioDeDemanda) => void; aoMudarImagens: (m?: string) => void }) {
  // A versão lançada não aparece nas opções; a demanda nela segue onde está se ninguém mexer.
  const versoes = d.versao && !opcoes.versoes.some((v) => v.id === d.versao?.id) ? [...opcoes.versoes, d.versao] : opcoes.versoes;
  const inicial: FormularioDeDemanda = {
    tipo: d.tipo,
    titulo: d.titulo,
    detalhes: d.detalhes,
    criterios: d.criterios.map((c) => ({ ...c })),
    prioridade: d.prioridade,
    status: d.status,
    responsavel: d.responsavel ? String(d.responsavel.id) : "",
    area: d.area,
    empresa: d.empresa ? String(d.empresa.id) : "",
    prazo: d.prazo ?? "",
    versao: d.versao_id === null ? "" : String(d.versao_id),
    pontos: d.pontos === null ? "" : String(d.pontos),
  };
  return (
    <div onKeyDown={(e) => e.key === "Escape" && aoCancelar()}>
      <FormularioDaDemanda modo="editar" codigo={d.codigo} inicial={inicial} opcoes={{ ...opcoes, versoes }} git={d.git_detalhe} imagens={<ImagensDaDemanda codigo={d.codigo} imagens={d.imagens_de_referencia} travado={false} aoMudar={aoMudarImagens} />} ocupado={ocupado} erro={erro} voltarPara={`/demandas/${d.codigo}`} aoEnviar={aoEnviar} />
    </div>
  );
}

function CriteriosDaDemanda({ d, travado, aoMarcar }: { d: Demanda; travado: boolean; aoMarcar: (c: CriterioDaDemanda[]) => void }) {
  if (d.criterios.length === 0) return null;
  return (
    <>
      <div className="wl-field__label mt-[18px] mb-1">
        Critérios de aceite · {d.criterios_feitos.feitos} de {d.criterios_feitos.total}
      </div>
      <ul className="m-0 flex list-none flex-col p-0">
        {d.criterios.map((c, i) => (
          <li key={i}>
            <button
              type="button"
              role="checkbox"
              aria-checked={!!c.feito}
              disabled={travado}
              onClick={() => aoMarcar(d.criterios.map((x, j) => (j === i ? { ...x, feito: !x.feito } : x)))}
              className="flex w-full items-center gap-2.5 border-0 bg-transparent px-0 py-1.5 text-left text-[14px] text-ink disabled:cursor-default"
            >
              <CaixaDoCriterio feito={!!c.feito} />
              {c.texto}
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}

function Comentarios({ d, aoComentar }: { d: Demanda; aoComentar: (mensagem: string) => void }) {
  const [texto, setTexto] = useState("");
  const comentar = useMutation({
    mutationFn: () => api.comentar(d.codigo, texto),
    onSuccess: (r) => {
      setTexto("");
      aoComentar(r.mensagem);
    },
  });
  return (
    <section className="wl-panel">
      <div className="wl-panel__head">
        <h2 className="wl-panel__title">Comentários</h2>
        <Rotulo>{d.comentarios.length}</Rotulo>
      </div>
      {d.comentarios.length > 0 ? (
        <LinhaDoTempo>
          {d.comentarios.map((c) => (
            <Item key={c.id}>
              <b className="font-semibold">{c.autor.nome}</b> <Rotulo>{dataCurta(c.criado_em)}</Rotulo>
              <br />
              <span className="whitespace-pre-wrap">{c.texto}</span>
            </Item>
          ))}
        </LinhaDoTempo>
      ) : (
        <p className="m-0 text-body text-ink-muted">Nenhum comentário ainda.</p>
      )}
      <form
        className="mt-3 flex flex-col gap-2.5"
        onSubmit={(e) => {
          e.preventDefault();
          if (texto.trim()) comentar.mutate();
        }}
      >
        <label className="wl-field wl-field--cheio">
          <span className="wl-field__label">Escrever comentário</span>
          <textarea className="wl-input h-auto min-h-[80px] w-full resize-y pt-3" value={texto} maxLength={5000} onChange={(e) => setTexto(e.target.value)} placeholder="O que a equipe precisa saber" />
        </label>
        {comentar.isError && <span className="text-caption text-critical-ink">{mensagemDoErro(comentar.error)}</span>}
        <div className="flex justify-end">
          <Button compacto variante="solido" type="submit" disabled={!texto.trim() || comentar.isPending}>
            Comentar
          </Button>
        </div>
      </form>
    </section>
  );
}

/** "Branch criada → movida para Em andamento": o começo em negrito, como na tela. */
function TextoDoEvento({ texto }: { texto: string }) {
  const corte = texto.search(/ → | por /);
  if (corte < 0) return <b className="font-semibold">{texto}</b>;
  return (
    <>
      <b className="font-semibold">{texto.slice(0, corte)}</b>
      {texto.slice(corte)}
    </>
  );
}

function LinhaDoGit({ item, agora }: { item: ItemDaLinhaDoTempo; agora: Date }) {
  if (item.tipo === "commit") {
    return (
      <Item verde>
        <a href={item.url} target="_blank" rel="noreferrer" className="font-mono text-[13px]">
          {item.sha}
        </a>{" "}
        {item.texto}{" "}
        <Rotulo>
          · {item.autor} · {haQuanto(item.quando, agora)}
        </Rotulo>
      </Item>
    );
  }
  return (
    <Item>
      <TextoDoEvento texto={item.texto} />{" "}
      <Rotulo>
        · {item.automatico ? "automático · " : ""}
        {dataCurta(item.quando)}
      </Rotulo>
    </Item>
  );
}

function PainelGit({ d, opcoes }: { d: Demanda; opcoes: OpcoesDasDemandas }) {
  const g = d.git_detalhe;
  const [agora] = useState(() => new Date());
  return (
    <section className="wl-panel flex flex-col gap-2.5" aria-label="Git">
      <div className="wl-panel__head mb-0">
        <h2 className="wl-panel__title flex items-center gap-2 text-[20px]">
          <Icone de={FolderGit2} /> Git
        </h2>
        <StatusBadge compacto tom={TOM_DO_STATUS[d.status]}>
          {rotuloDe(opcoes.status, d.status)}
        </StatusBadge>
      </div>
      {g.branch ? <BranchDoGitHub branch={g.branch} url={g.branch_url} /> : <BranchParaCopiar branch={d.branch_sugerida} />}
      {g.pr && <LinhaDoPr pr={g.pr} />}
      {g.linha_do_tempo.length > 0 && (
        <LinhaDoTempo>
          {g.linha_do_tempo.map((item, i) => (
            <LinhaDoGit key={`${item.tipo}-${item.sha ?? i}`} item={item} agora={agora} />
          ))}
        </LinhaDoTempo>
      )}
      <p className="m-0 text-[13px] leading-[18px] text-ink-muted">{g.ligada ? g.regra : "GitHub desligado: a demanda só muda de coluna pela equipe."}</p>
    </section>
  );
}
