"use client";

import { Ban, Bell, Building2, CheckCheck, CreditCard, FileText, Hourglass, Phone, ShieldAlert, Wallet, Wrench } from "lucide-react";
import Link from "next/link";
import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent as TeclaDoReact, type RefObject } from "react";
import { createPortal } from "react-dom";
import { Icone } from "@/design-system";
import type { NotificacaoDoSino } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { avisosPorDia, contadorDoSino, horaNoSino, linhasDoAviso } from "@/lib/perfil";

// Pop-up do sino no computador (AUT-22, versão 3 do Design System, escolhida pelo dono): 420 px, até 640 px ou a altura da tela, à direita
// do menu e na altura do sino, por cima do conteúdo e sem escurecer. No celular o sino abre a gaveta de baixo (Sino.tsx).

const LARGURA = 420;
const ALTURA_MAXIMA = 640;
const FOLGA = 12;

function iconeDoTipo(tipo: string) {
  if (tipo === "aprovacao_pedida") return CheckCheck;
  if (tipo === "parcela_atrasada") return Wallet;
  if (tipo.startsWith("documento_")) return FileText;
  if (tipo.startsWith("manutencao_")) return Wrench;
  // Painel da plataforma (PLT-23)
  if (tipo === "empresa_nova" || tipo === "compra_espera") return Building2;
  if (tipo === "teste_acabando") return Hourglass;
  if (tipo === "fatura_atrasada") return Wallet;
  if (tipo === "cartao_recusado") return CreditCard;
  if (tipo === "ligar_para_empresa") return Phone;
  if (tipo === "empresa_suspensa" || tipo === "cancelamento_marcado") return Ban;
  if (tipo === "acesso_bloqueado" || tipo === "suporte_bloqueado") return ShieldAlert;
  return Bell;
}

type PropsDaLista = {
  avisos: NotificacaoDoSino[] | undefined;
  aba: "todas" | "nao_lidas";
  aoMudarAba: (a: "todas" | "nao_lidas") => void;
  naoLidas: number;
  agora: Date;
  aoAbrir: (n: NotificacaoDoSino) => void;
  aoMarcarTodas: () => void;
  /** Chamado ao seguir o link do rodapé, para fechar o pop-up. */
  aoSair?: () => void;
  erro?: unknown;
  carregando?: boolean;
};

/** O miolo do pop-up: cabeçalho, filtro, avisos por dia e o caminho para "Avisos para mim". Exportado para o teste. */
export function AvisosPorDia({ avisos, aba, aoMudarAba, naoLidas, agora, aoAbrir, aoMarcarTodas, aoSair, erro, carregando }: PropsDaLista) {
  const contador = contadorDoSino(naoLidas);
  const filtros = [
    { valor: "todas" as const, rotulo: "Todas" },
    { valor: "nao_lidas" as const, rotulo: contador ? `Não lidas ${contador}` : "Não lidas" },
  ];
  return (
    <>
      <div className="flex items-center justify-between gap-3">
        <h2 className="m-0 text-heading">Notificações</h2>
        <button type="button" className="text-caption font-medium disabled:text-ink-muted" onClick={aoMarcarTodas} disabled={naoLidas === 0}>
          Marcar todas como lidas
        </button>
      </div>
      <div role="group" aria-label="Filtro" className="flex gap-2">
        {filtros.map((f) => (
          <button key={f.valor} type="button" aria-pressed={aba === f.valor} onClick={() => aoMudarAba(f.valor)} className={`wl-btn wl-btn--sm h-8 px-3.5 ${aba === f.valor ? "wl-btn--solid" : "wl-btn--quiet"}`}>
            {f.rotulo}
          </button>
        ))}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        {erro ? (
          <p role="alert" className="m-0 text-body text-critical-ink">
            {mensagemDoErro(erro)}
          </p>
        ) : carregando ? (
          <p className="m-0 text-body text-ink-muted" aria-busy="true">
            Carregando…
          </p>
        ) : avisos && avisos.length > 0 ? (
          avisosPorDia(avisos, agora).map((bloco) => (
            <section key={bloco.dia} aria-label={bloco.dia}>
              <h3 className="m-0 py-1 text-overline uppercase text-ink-muted">{bloco.dia}</h3>
              <ul className="m-0 list-none p-0">
                {bloco.avisos.map((n) => {
                  const linhas = linhasDoAviso(n);
                  return (
                    <li key={n.id} className="border-b border-line last:border-b-0">
                      <button type="button" onClick={() => aoAbrir(n)} className="flex w-full items-start gap-3 py-3 text-left">
                        <span className={`grid size-10 shrink-0 place-items-center rounded-md ${n.urgente ? "bg-critical-soft text-critical-ink" : "bg-surface-sunken"}`}>
                          <Icone de={iconeDoTipo(n.tipo)} />
                        </span>
                        <span className="flex min-w-0 flex-1 flex-col">
                          <span className="text-body font-medium">{linhas.titulo}</span>
                          {linhas.detalhe && <span className="text-caption">{linhas.detalhe}</span>}
                          <span className="text-small text-ink-muted">
                            {horaNoSino(n.criado_em, agora)}
                            {n.urgente && <span className="font-medium text-critical-ink"> · Urgente</span>}
                          </span>
                        </span>
                        {n.lida_em === null && <span className="mt-2 size-2 shrink-0 rounded-full bg-ink" role="img" aria-label="Não lida" />}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))
        ) : (
          <p className="m-0 py-4 text-body text-ink-muted">{aba === "nao_lidas" ? "Nenhum aviso novo." : "Nada por aqui ainda."}</p>
        )}
      </div>
      <div className="border-t border-line pt-3 text-center">
        <Link href="/perfil#avisos" onClick={aoSair} className="text-caption text-ink-muted underline">
          Escolher avisos em Meu perfil
        </Link>
      </div>
    </>
  );
}

/** Onde o pop-up fica: à direita do menu, na altura do sino, sem passar do fim da tela. */
function lugar(sino: HTMLElement | null) {
  if (!sino) return { top: FOLGA, left: FOLGA, maxHeight: ALTURA_MAXIMA };
  const botao = sino.getBoundingClientRect();
  const menu = sino.closest(".wl-sidebar")?.getBoundingClientRect();
  const top = Math.max(FOLGA, botao.top);
  const left = Math.max(FOLGA, Math.min((menu ?? botao).right + FOLGA, window.innerWidth - LARGURA - FOLGA));
  return { top, left, maxHeight: Math.min(ALTURA_MAXIMA, window.innerHeight - top - FOLGA) };
}

/**
 * Caixa flutuante, sem cortina. Vai por portal para o `body`, porque o menu lateral tem rolagem própria e cortaria o conteúdo.
 * O foco entra nela ao abrir; Esc e sair com Tab fecham e devolvem o foco ao sino; clique fora fecha (o clique no sino é dele, que alterna).
 */
export function PopupDoSino({ sino, aoFechar, ...lista }: PropsDaLista & { sino: RefObject<HTMLButtonElement | null>; aoFechar: () => void }) {
  const caixa = useRef<HTMLDivElement>(null);
  const [posicao, setPosicao] = useState(() => lugar(sino.current));

  useLayoutEffect(() => {
    const medir = () => setPosicao(lugar(sino.current));
    medir();
    window.addEventListener("resize", medir);
    // `true`: a rolagem do menu lateral não sobe até a janela.
    window.addEventListener("scroll", medir, true);
    return () => {
      window.removeEventListener("resize", medir);
      window.removeEventListener("scroll", medir, true);
    };
  }, [sino]);

  useEffect(() => caixa.current?.focus(), []);

  useEffect(() => {
    const aoClicar = (e: PointerEvent) => {
      const alvo = e.target as Node;
      if (!caixa.current?.contains(alvo) && !sino.current?.contains(alvo)) aoFechar();
    };
    const aoTeclar = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      aoFechar();
      sino.current?.focus();
    };
    document.addEventListener("pointerdown", aoClicar);
    document.addEventListener("keydown", aoTeclar);
    return () => {
      document.removeEventListener("pointerdown", aoClicar);
      document.removeEventListener("keydown", aoTeclar);
    };
  }, [sino, aoFechar]);

  // O portal fica no fim do `body`: sem isto o Tab sairia da página, e o Shift+Tab voltaria ao conteúdo com o pop-up aberto.
  function aoTabular(e: TeclaDoReact<HTMLDivElement>) {
    if (e.key !== "Tab" || !caixa.current) return;
    const controles = caixa.current.querySelectorAll<HTMLElement>("button:not([disabled]), a[href]");
    const saindo = e.shiftKey
      ? document.activeElement === controles[0] || document.activeElement === caixa.current
      : document.activeElement === controles[controles.length - 1];
    if (!saindo) return;
    e.preventDefault();
    aoFechar();
    sino.current?.focus();
  }

  return createPortal(
    <div ref={caixa} role="dialog" aria-label="Notificações" tabIndex={-1} onKeyDown={aoTabular} style={posicao} className="fixed z-50 flex w-[420px] flex-col gap-3 rounded-lg border border-line bg-surface p-5 text-ink shadow-pop">
      <AvisosPorDia {...lista} aoSair={aoFechar} />
    </div>,
    document.body,
  );
}
