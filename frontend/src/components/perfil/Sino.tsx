"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Icone } from "@/design-system";
import { perfil, type NotificacaoDoSino } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { contadorDoSino, linkSeguro, quandoDoAviso } from "@/lib/perfil";
import { useSessao } from "@/lib/sessao";

// Sino no topo (AUT-22, USR-17), no computador e na versão celular. O número vem da API ("9+" acima de 9) e se atualiza a cada 60 s com a
// aba visível, sem WebSocket. Abrir a lista não marca nada como lido; tocar num aviso marca aquele e segue o `link`, que só vale se for
// um caminho interno. Só a lista, sem escolha por canal: no lugar, "Escolher avisos em Meu perfil". O suporte Giro não tem sino (PLT-07).

const CHAVE_DO_SINO = ["sino"] as const;
const INTERVALO_MS = 60_000;

type Aba = "todas" | "nao_lidas";

function Aviso({ n, agora, aoAbrir }: { n: NotificacaoDoSino; agora: Date; aoAbrir: (n: NotificacaoDoSino) => void }) {
  const nova = n.lida_em === null;
  return (
    <li className="border-b border-line last:border-b-0">
      <button type="button" onClick={() => aoAbrir(n)} className="flex w-full items-start gap-3 py-3 text-left">
        <span className="min-w-0 flex-1">
          <span className="block text-body font-medium">
            {n.titulo}
            {nova && <span className="ml-2 inline-block size-2 rounded-full bg-ink align-[1px]" role="img" aria-label="Não lida" />}
          </span>
          {n.urgente && <span className="block text-caption text-critical-ink">Urgente</span>}
        </span>
        <span className="shrink-0 text-caption text-ink-muted">{quandoDoAviso(n.criado_em, agora)}</span>
      </button>
    </li>
  );
}

/** A lista do sino: abas Todas e Não lidas, "Marcar todas como lidas" e o caminho para "Avisos para mim". Exportada para o teste. */
export function ListaDoSino({
  avisos,
  aba,
  aoMudarAba,
  naoLidas,
  agora,
  aoAbrir,
  aoMarcarTodas,
  erro,
  carregando,
}: {
  avisos: NotificacaoDoSino[] | undefined;
  aba: Aba;
  aoMudarAba: (a: Aba) => void;
  naoLidas: number;
  agora: Date;
  aoAbrir: (n: NotificacaoDoSino) => void;
  aoMarcarTodas: () => void;
  erro?: unknown;
  carregando?: boolean;
}) {
  const contador = contadorDoSino(naoLidas);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <h2 className="m-0 flex-1 text-heading">Notificações</h2>
        <button type="button" className="wl-btn wl-btn--sm" onClick={aoMarcarTodas} disabled={naoLidas === 0}>
          Marcar todas como lidas
        </button>
      </div>
      <div className="flex gap-2" role="group" aria-label="Filtro">
        {(
          [
            ["todas", "Todas"],
            ["nao_lidas", "Não lidas"],
          ] as const
        ).map(([valor, rotulo]) => (
          <button key={valor} type="button" aria-pressed={aba === valor} onClick={() => aoMudarAba(valor)} className={`inline-flex h-10 items-center gap-2 rounded-pill px-4 text-body ${aba === valor ? "bg-solid text-on-solid" : "bg-surface-sunken text-ink"}`}>
            {rotulo}
            {valor === "nao_lidas" && contador && <span className="wl-count">{contador}</span>}
          </button>
        ))}
      </div>
      {erro ? (
        <p role="alert" className="m-0 text-body text-critical-ink">
          {mensagemDoErro(erro)}
        </p>
      ) : carregando ? (
        <p className="m-0 text-body text-ink-muted" aria-busy="true">
          Carregando…
        </p>
      ) : avisos && avisos.length > 0 ? (
        <ul className="m-0 max-h-[60vh] list-none overflow-y-auto p-0">
          {avisos.map((n) => (
            <Aviso key={n.id} n={n} agora={agora} aoAbrir={aoAbrir} />
          ))}
        </ul>
      ) : (
        <p className="m-0 py-4 text-body text-ink-muted">{aba === "nao_lidas" ? "Nenhum aviso novo." : "Nada por aqui ainda."}</p>
      )}
      <Link href="/perfil#avisos" className="text-caption text-ink-muted underline">
        Escolher avisos em Meu perfil
      </Link>
    </div>
  );
}

/** O botão do sino com o número de não lidas e a lista aberta por cima da tela. */
export function Sino() {
  const { eu } = useSessao();
  const router = useRouter();
  const cliente = useQueryClient();
  const [aberto, setAberto] = useState(false);
  const [aba, setAba] = useState<Aba>("todas");
  const caixa = useRef<HTMLDivElement>(null);
  const semSino = eu.suporte !== null;

  const todas = useQuery({ queryKey: [...CHAVE_DO_SINO, "todas"], queryFn: () => perfil.notificacoes(), refetchInterval: INTERVALO_MS, enabled: !semSino, retry: false });
  const naoLidasLista = useQuery({ queryKey: [...CHAVE_DO_SINO, "nao_lidas"], queryFn: () => perfil.notificacoes({ nao_lidas: true }), enabled: aberto && aba === "nao_lidas" && !semSino, retry: false });

  const atualizar = () => void cliente.invalidateQueries({ queryKey: CHAVE_DO_SINO });
  const ler = useMutation({ mutationFn: (id: number) => perfil.lerNotificacao(id), onSuccess: atualizar });
  const lerTodas = useMutation({ mutationFn: () => perfil.lerTodasAsNotificacoes(), onSuccess: atualizar });

  // Escape e clique fora fecham.
  useEffect(() => {
    if (!aberto) return;
    const aoTeclar = (e: KeyboardEvent) => e.key === "Escape" && setAberto(false);
    const aoClicar = (e: MouseEvent) => caixa.current && !caixa.current.contains(e.target as Node) && setAberto(false);
    window.addEventListener("keydown", aoTeclar);
    window.addEventListener("mousedown", aoClicar);
    return () => {
      window.removeEventListener("keydown", aoTeclar);
      window.removeEventListener("mousedown", aoClicar);
    };
  }, [aberto]);

  if (semSino) return null;

  const naoLidas = todas.data?.nao_lidas ?? 0;
  const contador = contadorDoSino(naoLidas);
  const lista = aba === "nao_lidas" ? naoLidasLista : todas;

  function abrirAviso(n: NotificacaoDoSino) {
    if (n.lida_em === null) ler.mutate(n.id);
    const destino = linkSeguro(n);
    setAberto(false);
    if (destino) router.push(destino);
  }

  return (
    <div ref={caixa} className="relative">
      <button type="button" className="wl-icon-btn" aria-label={contador ? `Notificações, ${naoLidas} não lidas` : "Notificações"} aria-expanded={aberto} aria-haspopup="dialog" onClick={() => setAberto((v) => !v)}>
        <Icone de={Bell} />
        {contador && (
          <span className="wl-count absolute -right-1 -top-1" style={{ background: "var(--brand)", color: "var(--on-brand)" }} aria-hidden="true">
            {contador}
          </span>
        )}
      </button>
      {aberto && (
        <div role="dialog" aria-label="Notificações" className="fixed inset-x-4 top-[72px] z-40 rounded-xl bg-surface p-4 shadow-pop md:absolute md:inset-x-auto md:right-0 md:top-[56px] md:w-[420px]">
          <ListaDoSino
            avisos={lista.data?.resultados}
            aba={aba}
            aoMudarAba={setAba}
            naoLidas={naoLidas}
            agora={new Date()}
            aoAbrir={abrirAviso}
            aoMarcarTodas={() => lerTodas.mutate()}
            erro={lista.isError ? lista.error : undefined}
            carregando={lista.isPending}
          />
        </div>
      )}
    </div>
  );
}
