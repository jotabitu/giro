"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Gaveta, Icone, LinhaDeLista, ListaDeLinhas, SegmentedControl } from "@/design-system";
import type { NotificacaoDoSino } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { useAgora } from "@/lib/ambiente";
import { contadorDoSino, linhasDoAviso, linkSeguro, quandoDoAviso } from "@/lib/perfil";
import { FonteDaEmpresa, FonteDoPainel, useFonte } from "./fonte";
import { PopupDoSino } from "./PopupDoSino";

// Sino no topo (AUT-22, USR-17), no computador e na versão celular. O número vem da API ("9+" acima de 9) e se atualiza a cada 60 s com a
// aba visível, sem WebSocket. Abrir a lista não marca nada como lido; tocar num aviso marca aquele e segue o `link`, que só vale se for
// um caminho interno. Só a lista, sem escolha por canal: no lugar, "Escolher avisos em Meu perfil". O suporte Giro não tem sino (PLT-07).

const CHAVE_DO_SINO = ["sino"] as const;
const INTERVALO_MS = 60_000;

type Aba = "todas" | "nao_lidas";

function Aviso({ n, agora, aoAbrir, comNomeDoTipo }: { n: NotificacaoDoSino; agora: Date; aoAbrir: (n: NotificacaoDoSino) => void; comNomeDoTipo: boolean }) {
  const nova = n.lida_em === null;
  // No painel (PLT-23) `titulo` é a linha de baixo: o nome do tipo vai em cima, como no pop-up.
  const linhas = comNomeDoTipo ? linhasDoAviso(n) : null;
  return (
    <LinhaDeLista
      titulo={
        <button type="button" onClick={() => aoAbrir(n)} className="text-left">
          {linhas ? (
            <>
              <span className="block">
                {linhas.titulo}
                {nova && <span className="ml-2 inline-block size-2 rounded-full bg-ink align-[1px]" role="img" aria-label="Não lida" />}
              </span>
              {linhas.detalhe && <span className="block text-caption font-normal">{linhas.detalhe}</span>}
            </>
          ) : (
            <>
              {n.titulo}
              {nova && <span className="ml-2 inline-block size-2 rounded-full bg-ink align-[1px]" role="img" aria-label="Não lida" />}
            </>
          )}
        </button>
      }
      apoio={
        <>
          {n.urgente && <span className="text-critical-ink">Urgente · </span>}
          {quandoDoAviso(n.criado_em, agora)}
        </>
      }
    />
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
  comNomeDoTipo = false,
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
  /** Painel: mostra o nome do tipo em cima de cada aviso. */
  comNomeDoTipo?: boolean;
}) {
  const contador = contadorDoSino(naoLidas);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-end gap-2">
        <button type="button" className="wl-btn wl-btn--sm" onClick={aoMarcarTodas} disabled={naoLidas === 0}>
          Marcar todas como lidas
        </button>
      </div>
      <SegmentedControl
        rotulo="Filtro"
        cheio
        valor={aba}
        aoMudar={aoMudarAba}
        opcoes={[
          { valor: "todas", rotulo: "Todas" },
          { valor: "nao_lidas", rotulo: contador ? `Não lidas ${contador}` : "Não lidas" },
        ]}
      />
      {erro ? (
        <p role="alert" className="m-0 text-body text-critical-ink">
          {mensagemDoErro(erro)}
        </p>
      ) : carregando ? (
        <p className="m-0 text-body text-ink-muted" aria-busy="true">
          Carregando…
        </p>
      ) : avisos && avisos.length > 0 ? (
        <ListaDeLinhas rotulo="Avisos">
          {avisos.map((n) => (
            <Aviso key={n.id} n={n} agora={agora} aoAbrir={aoAbrir} comNomeDoTipo={comNomeDoTipo} />
          ))}
        </ListaDeLinhas>
      ) : (
        <p className="m-0 py-4 text-body text-ink-muted">{aba === "nao_lidas" ? "Nenhum aviso novo." : "Nada por aqui ainda."}</p>
      )}
      <Link href="/perfil#avisos" className="text-caption text-ink-muted underline">
        Escolher avisos em Meu perfil
      </Link>
    </div>
  );
}

/** O botão do sino com o número de não lidas. No computador abre o pop-up ao lado do menu; no celular, a gaveta de baixo, com foco preso. */
export function Sino({ noMenu = false }: { noMenu?: boolean }) {
  return (
    <FonteDaEmpresa>
      <SinoDaFonte noMenu={noMenu} />
    </FonteDaEmpresa>
  );
}

/** O sino do painel da plataforma (`PLT-23`): o mesmo, com os avisos da equipe Giro. */
export function SinoDoPainel({ noMenu = false }: { noMenu?: boolean }) {
  return (
    <FonteDoPainel>
      <SinoDaFonte noMenu={noMenu} />
    </FonteDoPainel>
  );
}

function SinoDaFonte({ noMenu }: { noMenu: boolean }) {
  const { eu, api: perfil, rotaDoAviso, variante } = useFonte();
  const agora = useAgora();
  const router = useRouter();
  const cliente = useQueryClient();
  const [aberto, setAberto] = useState(false);
  const [aba, setAba] = useState<Aba>("todas");
  const [celular, setCelular] = useState(false);
  const semSino = eu.suporte !== null;
  const botao = useRef<HTMLButtonElement>(null);
  const rota = usePathname();
  const fechar = useCallback(() => setAberto(false), []);

  // Navegou (por um aviso ou pelo menu): o sino fecha.
  useEffect(() => setAberto(false), [rota]);

  useEffect(() => {
    const consulta = window.matchMedia("(max-width: 720px)");
    const ler = () => setCelular(consulta.matches);
    ler();
    consulta.addEventListener("change", ler);
    return () => consulta.removeEventListener("change", ler);
  }, []);

  const todas = useQuery({ queryKey: [...CHAVE_DO_SINO, "todas"], queryFn: () => perfil.notificacoes(), refetchInterval: INTERVALO_MS, refetchIntervalInBackground: false, enabled: !semSino, retry: false });
  const naoLidasLista = useQuery({ queryKey: [...CHAVE_DO_SINO, "nao_lidas"], queryFn: () => perfil.notificacoes({ nao_lidas: true }), enabled: aberto && aba === "nao_lidas" && !semSino, retry: false });

  const atualizar = () => void cliente.invalidateQueries({ queryKey: CHAVE_DO_SINO });
  const ler = useMutation({ mutationFn: (id: number) => perfil.lerNotificacao(id), onSuccess: atualizar });
  const lerTodas = useMutation({ mutationFn: () => perfil.lerTodasAsNotificacoes(), onSuccess: atualizar });

  if (semSino) return null;

  const naoLidas = todas.data?.nao_lidas ?? 0;
  const contador = contadorDoSino(naoLidas);
  const lista = aba === "nao_lidas" ? naoLidasLista : todas;

  function abrirAviso(n: NotificacaoDoSino) {
    if (n.lida_em === null) ler.mutate(n.id);
    const destino = linkSeguro(n);
    setAberto(false);
    if (destino) router.push(rotaDoAviso(destino));
  }

  const props = {
    avisos: lista.data?.resultados,
    aba,
    aoMudarAba: setAba,
    naoLidas,
    agora,
    aoAbrir: abrirAviso,
    aoMarcarTodas: () => lerTodas.mutate(),
    erro: lista.isError ? lista.error : undefined,
    carregando: lista.isPending,
  };

  return (
    <>
      <button
        ref={botao}
        type="button"
        className={noMenu ? "wl-icon-btn wl-icon-btn--sunken size-11" : "wl-icon-btn"}
        aria-label={contador ? `Notificações, ${naoLidas} não lidas` : "Notificações"}
        aria-haspopup="dialog"
        aria-expanded={aberto}
        onClick={() => setAberto((a) => !a)}
      >
        <Icone de={Bell} />
        {contador && (
          <span className="wl-count absolute -right-1 -top-1" aria-hidden="true">
            {contador}
          </span>
        )}
      </button>
      {celular ? (
        <Gaveta aberto={aberto} aoFechar={fechar} titulo="Notificações" lado="baixo">
          <ListaDoSino {...props} comNomeDoTipo={variante === "plataforma"} />
        </Gaveta>
      ) : (
        aberto && <PopupDoSino sino={botao} aoFechar={fechar} {...props} />
      )}
    </>
  );
}
