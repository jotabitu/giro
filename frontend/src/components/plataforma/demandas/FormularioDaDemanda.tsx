"use client";

import { Check, Copy, FolderGit2, Plus, X } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";
import { Button, Icone, SelectField, TextField } from "@/design-system";
import type { CriterioDaDemanda, Demanda, OpcoesDasDemandas, PedidoDeCriarDemanda, PrioridadeDeDemanda, StatusDeDemanda, TipoDeDemanda } from "@/lib/api";
import { branchSugerida } from "@/lib/demandas";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { BranchDoGitHub, CaixaDoCriterio, LinhaDoPr, Rotulo } from "./pecas";

// Formulário da demanda (Plat-Demanda-Nova, T-543): o mesmo na criação e na edição. No topo, logo abaixo do título, o
// Git: o código, a branch (a achada no GitHub ou a sugerida para copiar) e o PR (PLT-28). Abaixo, à esquerda o que
// mudar e à direita a organização.

/** O que o formulário mostra do GitHub na edição; na criação ainda não há branch nem PR. */
export type GitNoFormulario = Pick<Demanda["git_detalhe"], "ligada" | "branch" | "branch_url" | "pr">;

export type FormularioDeDemanda = {
  tipo: TipoDeDemanda;
  titulo: string;
  detalhes: string;
  criterios: CriterioDaDemanda[];
  prioridade: PrioridadeDeDemanda;
  status: StatusDeDemanda;
  responsavel: string;
  area: string;
  empresa: string;
  prazo: string;
  versao: string;
  pontos: string;
};

export function formularioVazio(versaoId: string | null): FormularioDeDemanda {
  return { tipo: "melhoria", titulo: "", detalhes: "", criterios: [], prioridade: "media", status: "ideias", responsavel: "", area: "", empresa: "", prazo: "", versao: versaoId ?? "", pontos: "" };
}

export function corpoDoFormulario(f: FormularioDeDemanda): PedidoDeCriarDemanda {
  return {
    tipo: f.tipo,
    titulo: f.titulo,
    detalhes: f.detalhes,
    criterios: f.criterios.filter((c) => c.texto.trim()),
    prioridade: f.prioridade,
    status: f.status,
    responsavel_id: f.responsavel === "" ? null : Number(f.responsavel),
    area: f.area as PedidoDeCriarDemanda["area"],
    empresa_id: f.empresa === "" ? null : Number(f.empresa),
    prazo: f.prazo === "" ? null : f.prazo,
    versao_id: f.versao === "" ? null : Number(f.versao),
    pontos: f.pontos === "" ? null : Number(f.pontos),
  };
}

const CAMPOS = ["titulo", "detalhes", "criterios", "prioridade", "status", "responsavel_id", "area", "empresa_id", "prazo", "versao_id", "pontos", "tipo"];

export function FormularioDaDemanda({
  modo,
  codigo,
  inicial,
  opcoes,
  ocupado,
  erro,
  voltarPara,
  aoEnviar,
  git = null,
  imagens = null,
}: {
  modo: "nova" | "editar";
  codigo: string;
  git?: GitNoFormulario | null;
  /** A grade das imagens de referência (`ImagensDaDemanda` ou `ImagensDaNovaDemanda`). */
  imagens?: ReactNode;
  inicial: FormularioDeDemanda;
  opcoes: OpcoesDasDemandas;
  ocupado: boolean;
  erro: unknown;
  voltarPara: string;
  aoEnviar: (f: FormularioDeDemanda) => void;
}) {
  const [f, setF] = useState(inicial);
  const mudar = <K extends keyof FormularioDeDemanda>(campo: K, valor: FormularioDeDemanda[K]) => setF((atual) => ({ ...atual, [campo]: valor }));
  const geral = erro && !CAMPOS.some((c) => campoDoErro(erro, c)) ? mensagemDoErro(erro) : null;
  const branch = branchSugerida(opcoes.prefixos_da_branch[f.tipo] ?? "feat", codigo, f.titulo);
  // Na criação, a demanda nasce em Ideias ou Priorizado; as outras colunas são do trabalho (e do GitHub).
  const colunas = modo === "nova" ? opcoes.status.filter((o) => o.valor === "ideias" || o.valor === "priorizado") : opcoes.status.filter((o) => o.valor !== "cancelada");

  const enviar = (e: FormEvent) => {
    e.preventDefault();
    aoEnviar(f);
  };

  return (
    <form className="flex flex-col gap-6" onSubmit={enviar} noValidate>
      <header className="flex flex-wrap items-end gap-4">
        <div className="min-w-0">
          <div className="text-[14px] text-ink-muted">
            <Link href="/demandas" className="text-ink-muted">
              Demandas do Giro
            </Link>{" "}
            / {modo === "nova" ? "Nova" : <span className="font-mono text-[13px]">{codigo}</span>}
          </div>
          <h1 className="mt-1.5 mb-0 text-title md:text-display">{modo === "nova" ? "Nova demanda" : "Editar demanda"}</h1>
        </div>
        <div className="flex gap-2 md:ml-auto">
          <Link href={voltarPara} className="wl-btn wl-btn--quiet no-underline">
            Cancelar
          </Link>
          <Button variante="solido" type="submit" disabled={ocupado}>
            {modo === "nova" ? "Criar demanda" : "Salvar"}
          </Button>
        </div>
      </header>

      {geral && (
        <p role="alert" className="m-0 text-body text-critical-ink">
          {geral}
        </p>
      )}

      <FaixaDoGit codigo={codigo} branchSugerida={branch} git={git} />

      <div className="flex flex-wrap items-start gap-6">
        <section className="wl-panel flex min-w-0 flex-[999_1_560px] flex-col gap-[18px]">
          <div>
            <div className="wl-field__label mb-2">Tipo</div>
            <div className="flex flex-wrap gap-2" role="group" aria-label="Tipo">
              {opcoes.tipos.map((t) => (
                <button
                  key={t.valor}
                  type="button"
                  aria-pressed={f.tipo === t.valor}
                  onClick={() => mudar("tipo", t.valor as TipoDeDemanda)}
                  className={`h-[38px] rounded-pill border-0 px-3.5 text-[14px] ${f.tipo === t.valor ? "bg-solid text-on-solid" : "bg-surface-sunken text-ink"}`}
                >
                  {t.rotulo}
                </button>
              ))}
            </div>
          </div>
          <TextField cheio rotulo="Título" value={f.titulo} maxLength={150} autoFocus={modo === "nova"} onChange={(e) => mudar("titulo", e.target.value)} dica="Curto e no infinitivo do que precisa mudar" erro={campoDoErro(erro, "titulo")} />
          <label className="wl-field wl-field--cheio">
            <span className="wl-field__label">Detalhes</span>
            <textarea className="wl-input h-auto min-h-[150px] w-full resize-y pt-3 leading-[22px]" rows={7} value={f.detalhes} onChange={(e) => mudar("detalhes", e.target.value)} />
            <span className="wl-field__hint">O que acontece hoje, como deve ficar e onde.</span>
          </label>
          {imagens && (
            <div>
              <div className="wl-field__label mb-2">Imagens de referência</div>
              {imagens}
            </div>
          )}
          <Criterios criterios={f.criterios} aoMudar={(c) => mudar("criterios", c)} />
        </section>

        <aside className="flex min-w-0 flex-[1_1_300px] flex-col gap-6">
          <section className="wl-panel flex flex-col gap-3.5">
            <h2 className="m-0 text-[20px] leading-[26px] font-semibold">Organização</h2>
            <SelectField cheio rotulo="Prioridade" opcoes={opcoes.prioridades} value={f.prioridade} onChange={(e) => mudar("prioridade", e.target.value as PrioridadeDeDemanda)} />
            <SelectField cheio rotulo="Coluna" opcoes={colunas} value={f.status} onChange={(e) => mudar("status", e.target.value as StatusDeDemanda)} />
            <SelectField cheio rotulo="Responsável" vazio="Ninguém ainda" opcoes={opcoes.pessoas.map((p) => ({ valor: String(p.id), rotulo: p.nome }))} value={f.responsavel} onChange={(e) => mudar("responsavel", e.target.value)} erro={campoDoErro(erro, "responsavel_id")} />
            <SelectField cheio rotulo="Área do produto" vazio="Sem área" opcoes={opcoes.areas} value={f.area} onChange={(e) => mudar("area", e.target.value)} />
            <SelectField cheio rotulo="Origem" vazio="Interno" opcoes={opcoes.empresas.map((e) => ({ valor: String(e.id), rotulo: `Empresa: ${e.nome}` }))} value={f.empresa} onChange={(e) => mudar("empresa", e.target.value)} erro={campoDoErro(erro, "empresa_id")} />
            <TextField cheio rotulo="Prazo desejado" type="date" value={f.prazo} onChange={(e) => mudar("prazo", e.target.value)} erro={campoDoErro(erro, "prazo")} />
            <SelectField cheio rotulo="Versão do app" vazio="Backlog (sem versão)" opcoes={opcoes.versoes.map((v) => ({ valor: String(v.id), rotulo: v.numero }))} value={f.versao} onChange={(e) => mudar("versao", e.target.value)} erro={campoDoErro(erro, "versao_id")} />
            <TextField cheio rotulo="Pontos" type="number" inputMode="numeric" min={0} max={100} value={f.pontos} onChange={(e) => mudar("pontos", e.target.value)} dica="Opcional. Tamanho do trabalho." erro={campoDoErro(erro, "pontos")} />
          </section>
        </aside>
      </div>
    </form>
  );
}

/** O Git logo abaixo do título (PLT-28): o código, a branch e o PR. Sem branch, a sugerida com o botão de copiar. */
function FaixaDoGit({ codigo, branchSugerida, git }: { codigo: string; branchSugerida: string; git: GitNoFormulario | null }) {
  const temBranch = !!git?.branch;
  const dica = git?.pr ? null : temBranch ? "Abrindo o PR, a demanda vai para Em revisão sozinha." : "Criando a branch com esse nome, a demanda vai para Em andamento sozinha.";
  return (
    <section aria-label="Git" className="wl-panel grid items-end gap-x-6 gap-y-3 md:grid-cols-[auto_minmax(0,1.3fr)_minmax(0,1fr)]">
      <div className="flex flex-col gap-1.5">
        <h2 className="m-0 flex items-center gap-2 text-[20px] leading-[26px] font-semibold">
          <Icone de={FolderGit2} /> Git
        </h2>
        <span className="font-mono text-[13px] text-ink-muted">{codigo}</span>
      </div>
      <div className="flex min-w-0 flex-col gap-1.5">
        {temBranch && git ? (
          <>
            <Rotulo>Branch no GitHub</Rotulo>
            <BranchDoGitHub branch={git.branch} url={git.branch_url} />
          </>
        ) : (
          <BranchParaCopiar branch={branchSugerida} />
        )}
      </div>
      <div className="flex min-w-0 flex-col gap-1.5 pb-1">
        {git?.pr && <LinhaDoPr pr={git.pr} />}
        {dica && <p className="m-0 text-[13px] leading-[18px] text-ink-muted">{git && !git.ligada ? "GitHub desligado: a demanda só muda de coluna pela equipe." : dica}</p>}
      </div>
    </section>
  );
}

/** Lista de critérios de aceite: marcar, escrever, tirar e "Adicionar critério" no fim. */
function Criterios({ criterios, aoMudar }: { criterios: CriterioDaDemanda[]; aoMudar: (c: CriterioDaDemanda[]) => void }) {
  const trocar = (i: number, parcial: Partial<CriterioDaDemanda>) => aoMudar(criterios.map((c, j) => (j === i ? { ...c, ...parcial } : c)));
  return (
    <div>
      <div className="wl-field__label mb-2">Critérios de aceite</div>
      <ul className="m-0 flex list-none flex-col p-0">
        {criterios.map((c, i) => (
          <li key={i} className="flex items-center gap-2.5 py-1">
            <button type="button" role="checkbox" aria-checked={!!c.feito} aria-label={c.feito ? "Desmarcar critério" : "Marcar critério"} onClick={() => trocar(i, { feito: !c.feito })} className="border-0 bg-transparent p-0">
              <CaixaDoCriterio feito={!!c.feito} />
            </button>
            <input className="min-w-0 flex-1 border-0 bg-transparent py-1 text-[14px] text-ink outline-none focus-visible:underline" aria-label={`Critério ${i + 1}`} value={c.texto} maxLength={200} onChange={(e) => trocar(i, { texto: e.target.value })} placeholder="Escreva o critério" />
            <button type="button" className="wl-icon-btn wl-icon-btn--sm" aria-label={`Tirar critério ${i + 1}`} onClick={() => aoMudar(criterios.filter((_, j) => j !== i))}>
              <Icone de={X} className="size-4" />
            </button>
          </li>
        ))}
      </ul>
      <button type="button" onClick={() => aoMudar([...criterios, { texto: "", feito: false }])} className="flex items-center gap-2.5 border-0 bg-transparent px-0 py-1.5 text-[14px] text-ink-muted">
        <Icone de={Plus} className="size-5" />
        Adicionar critério
      </button>
    </div>
  );
}

/** O nome da branch numa caixa mono com o botão de copiar (`.copy` da tela). */
export function BranchParaCopiar({ branch }: { branch: string }) {
  const [copiado, setCopiado] = useState(false);
  return (
    <>
      <Rotulo>Branch sugerida</Rotulo>
      <div className="flex min-w-0 items-center gap-2 rounded-md bg-surface-sunken py-1.5 pr-1.5 pl-3.5 font-mono text-[13px]">
        <span className="min-w-0 flex-1 truncate" title={branch}>
          {branch}
        </span>
        <button
          type="button"
          aria-label={copiado ? "Copiado" : "Copiar nome da branch"}
          className="inline-grid size-[34px] shrink-0 place-items-center rounded-full border-0 bg-surface text-ink"
          onClick={() => {
            void navigator.clipboard?.writeText(branch).then(() => {
              setCopiado(true);
              setTimeout(() => setCopiado(false), 2000);
            });
          }}
        >
          <Icone de={copiado ? Check : Copy} className="size-4" />
        </button>
      </div>
    </>
  );
}
