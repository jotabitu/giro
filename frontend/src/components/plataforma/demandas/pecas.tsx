"use client";

import { GitBranch, GitPullRequest } from "lucide-react";
import type { ReactNode } from "react";
import { Icone } from "@/design-system";
import type { Demanda, OpcoesDasDemandas, ResumoDaDemanda } from "@/lib/api";
import { rotuloDe } from "@/lib/demandas";

// Peças das telas das Demandas do Giro (Plat-Demanda-Detalhe e Plat-Demanda-Nova, T-543).

/** Cor da etiqueta de cada tipo: Melhoria azul, Ajuste âmbar, Correção vermelha, Nova função na cor da marca. */
const COR_DO_TIPO: Record<string, string> = {
  melhoria: "bg-info-soft text-info-ink",
  ajuste: "bg-warning-soft text-warning-ink",
  correcao: "bg-critical-soft text-critical-ink",
  nova_funcao: "bg-brand-soft text-ink",
};

export function Etiqueta({ children, cor = "bg-surface-sunken text-ink" }: { children: ReactNode; cor?: string }) {
  return <span className={`inline-flex h-[22px] items-center whitespace-nowrap rounded-pill px-2 text-[12px] font-medium ${cor}`}>{children}</span>;
}

/** Tipo, prioridade (a média não aparece no cartão) e área do produto. */
export function EtiquetasDaDemanda({ d, opcoes, comMedia = false, comArea = false }: { d: Pick<ResumoDaDemanda, "tipo" | "prioridade" | "area">; opcoes: OpcoesDasDemandas; comMedia?: boolean; comArea?: boolean }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      <Etiqueta cor={COR_DO_TIPO[d.tipo]}>{rotuloDe(opcoes.tipos, d.tipo)}</Etiqueta>
      {(comMedia || d.prioridade !== "media") && <Etiqueta cor={d.prioridade === "urgente" ? "bg-critical-soft text-critical-ink" : undefined}>{rotuloDe(opcoes.prioridades, d.prioridade)}</Etiqueta>}
      {comArea && d.area && <Etiqueta>{rotuloDe(opcoes.areas, d.area)}</Etiqueta>}
    </span>
  );
}

/** A branch da demanda numa linha em fonte mono; com PR, o número dele no fim. */
export function LinhaDaBranch({ branch, pr, grande = false }: { branch: string; pr?: number | null; grande?: boolean }) {
  return (
    <span className={`flex min-w-0 items-center gap-1.5 rounded-sm bg-surface-sunken font-mono text-ink ${grande ? "px-3 py-2.5 text-[13px]" : "px-2 py-1.5 text-[12px]"}`}>
      <Icone de={GitBranch} className="size-3.5 shrink-0" />
      <span className="min-w-0 flex-1 truncate">{branch}</span>
      {pr != null && (
        <span className="inline-flex shrink-0 items-center gap-1 text-ink-muted">
          <Icone de={GitPullRequest} className="size-3.5" />#{pr}
        </span>
      )}
    </span>
  );
}

const ESTADO_DO_PR: Record<string, string> = { rascunho: "rascunho", aberto: "aberto", mesclado: "mesclado", fechado: "fechado sem merge" };

/** "PR #7 aberto na develop", com o link para o GitHub. */
export function LinhaDoPr({ pr }: { pr: NonNullable<Demanda["git_detalhe"]["pr"]> }) {
  return (
    <a href={pr.url} target="_blank" rel="noreferrer" className="flex min-w-0 items-center gap-2 text-[14px]">
      <Icone de={GitPullRequest} className="size-4 shrink-0" />
      <span className="min-w-0 truncate">
        PR #{pr.numero} {ESTADO_DO_PR[pr.estado]} na <span className="font-mono text-[13px]">{pr.base}</span>
      </span>
    </a>
  );
}

/** A branch achada no GitHub, com link quando a API manda o endereço. */
export function BranchDoGitHub({ branch, url }: { branch: string; url: string }) {
  if (!url) return <LinhaDaBranch branch={branch} grande />;
  return (
    <a href={url} target="_blank" rel="noreferrer" className="block min-w-0 no-underline">
      <LinhaDaBranch branch={branch} grande />
    </a>
  );
}

/** Caixa do critério de aceite, como `.chk` da tela: quadrado contornado; marcado, cheio com o visto. */
export function CaixaDoCriterio({ feito }: { feito: boolean }) {
  return (
    <i aria-hidden className={`grid size-5 shrink-0 place-items-center rounded-[6px] ${feito ? "bg-solid" : "shadow-[inset_0_0_0_1.5px_var(--ink-muted)]"}`}>
      {feito && <span className="-mt-0.5 block h-[5px] w-[9px] -rotate-45 border-b-2 border-l-2 border-on-solid" />}
    </i>
  );
}

/** Linha do tempo da tela (`.tline`): trilho à esquerda e um ponto por item; verde no commit. */
export function LinhaDoTempo({ children }: { children: ReactNode }) {
  return <ol className="relative m-0 list-none p-0 pl-[22px] before:absolute before:top-1.5 before:bottom-1.5 before:left-1.5 before:w-0.5 before:bg-line">{children}</ol>;
}

export function ItemDaLinhaDoTempo({ verde = false, children }: { verde?: boolean; children: ReactNode }) {
  return (
    <li className="relative py-2 text-[14px] leading-5">
      <span aria-hidden className={`absolute top-[13px] -left-[21px] size-2.5 rounded-full ${verde ? "bg-success" : "bg-surface shadow-[inset_0_0_0_2px_var(--ink)]"}`} />
      {children}
    </li>
  );
}

/** Linha chave e valor do painel Organização (`.kv`). */
export function ChaveValor({ chave, children }: { chave: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-3 border-b border-line py-[11px] text-[15px] last:border-b-0">
      <span className="text-ink-muted">{chave}</span>
      <span className="text-right font-medium">{children}</span>
    </div>
  );
}

export function Rotulo({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <span className={`text-[13px] text-ink-muted ${className}`}>{children}</span>;
}
