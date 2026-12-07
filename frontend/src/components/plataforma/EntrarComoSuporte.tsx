"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button, Panel, SegmentedControl } from "@/design-system";
import { plataforma, type PedidoDeAcessoDeSuporte } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { horaCurta } from "@/lib/formatos";
import { nomeDaEmpresa } from "@/lib/painel-plataforma";
import { ReconfirmacaoCancelada } from "@/lib/reconfirmar-2fa";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";

// Referência: docs/telas/html/Plat-Suporte-Acesso-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "POST empresas/{id}/acessos-suporte/".
// O motivo é um campo só (sem chamado no Giro, PLT-07). O `url_entrada` é de uso único: abre numa aba nova e não é guardado em lugar nenhum.

type Duracao = "15" | "30" | "60";
type Permissao = PedidoDeAcessoDeSuporte["permissao"];
const DURACOES: { valor: Duracao; rotulo: string; texto: string }[] = [
  { valor: "15", rotulo: "15 min", texto: "15 min" },
  { valor: "30", rotulo: "30 min", texto: "30 min" },
  { valor: "60", rotulo: "1 hora", texto: "1 hora" },
];
const PERMISSOES: { valor: Permissao; rotulo: string }[] = [
  { valor: "ver", rotulo: "Só ver" },
  { valor: "ver_editar", rotulo: "Ver e editar" },
];
const AVISOS = [
  "Os administradores da empresa recebem um aviso por e-mail agora.",
  "Tudo que você fizer fica na auditoria da empresa e na sua.",
  "Uma faixa “Modo suporte” aparece no topo enquanto durar.",
  "O link vale para uma entrada só.",
];

/** Abre o link numa aba nova, com `noopener` e `noreferrer`, e solta a referência: o link não fica em estado, armazenamento nem log. */
export function abrirEmAbaNova(url: string) {
  const a = document.createElement("a");
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.click();
}

/** Abre numa aba nova e diz se abriu: o navegador pode bloquear a aba aberta depois de uma espera (Safari, Firefox). */
function tentarAbrirEmAbaNova(url: string): boolean {
  const aba = window.open(url, "_blank");
  if (!aba) return false;
  aba.opener = null;
  return true;
}

/** Entrar como suporte (`Plat-Suporte-Acesso`): motivo, duração e permissão; pede a 2ª etapa recente se a API pedir (ADR 0046, item 5). */
export function EntrarComoSuporte({ id }: { id: number }) {
  const router = useRouter();
  const { executarComReconfirmacao } = useSessaoDoPainel();
  const [motivo, setMotivo] = useState("");
  const [duracao, setDuracao] = useState<Duracao>("30");
  const [permissao, setPermissao] = useState<Permissao>("ver");
  // Só o fim do acesso fica na tela; o link já foi aberto e não volta mais (PLT-07).
  const [aberto, setAberto] = useState<string | null>(null);
  // Aba bloqueada: o link fica só neste closure (ref), nunca em estado, cache ou armazenamento, e some ao ser usado.
  const reabrir = useRef<(() => void) | null>(null);
  const [bloqueado, setBloqueado] = useState(false);

  const empresa = useQuery({ queryKey: ["plataforma", "empresa", id], queryFn: () => plataforma.empresa(id) });
  const e = empresa.data;
  const semAcao = e !== undefined && !e.acoes.entrar_como_suporte;
  // Sem `acoes.entrar_como_suporte`, a página volta ao detalhe (contrato).
  useEffect(() => {
    if (semAcao && aberto === null) router.replace(`/plataforma/empresas/${id}`);
  }, [semAcao, aberto, id, router]);

  const abrir = useMutation({
    // O link é aberto aqui dentro e só `{ fim, bloqueado }` sai: `url_entrada` não chega ao cache do TanStack Query (PLT-07).
    mutationFn: async (): Promise<{ fim: string; bloqueado: boolean }> => {
      const corpo: PedidoDeAcessoDeSuporte = { motivo: motivo.trim(), duracao_minutos: Number(duracao) as PedidoDeAcessoDeSuporte["duracao_minutos"], permissao };
      const { url_entrada, fim } = await executarComReconfirmacao(() => plataforma.abrirAcessoDeSuporte(id, corpo));
      const bloqueado = !tentarAbrirEmAbaNova(url_entrada);
      reabrir.current = bloqueado ? () => { reabrir.current = null; setBloqueado(false); abrirEmAbaNova(url_entrada); } : null;
      return { fim, bloqueado };
    },
    onSuccess: ({ fim, bloqueado: foiBloqueado }) => {
      setBloqueado(foiBloqueado);
      setAberto(fim);
    },
  });

  const voltar = `/plataforma/empresas/${id}`;
  const nome = e ? nomeDaEmpresa(e) : "";
  const texto = DURACOES.find((d) => d.valor === duracao)?.texto ?? "";
  const pronto = motivo.trim().length > 0 && !abrir.isPending;

  if (empresa.isError) {
    return (
      <p role="alert" className="rounded-lg bg-critical-soft p-4 text-body text-critical-ink">
        {mensagemDoErro(empresa.error)}
      </p>
    );
  }
  if (!e || semAcao) {
    return (
      <p className="text-body text-ink-muted" aria-busy="true">
        Carregando a empresa…
      </p>
    );
  }

  if (aberto !== null) {
    return (
      <div className="mx-auto w-full max-w-[560px]">
        <Panel titulo="Acesso aberto" subtitulo={`na conta de ${nome}`}>
          <p className="mt-0 mb-4 text-body">
            {bloqueado ? "O navegador não abriu a aba nova. O link vale para uma entrada só." : "Uma aba nova abriu na conta da empresa."} O acesso vale até {horaCurta(aberto)}.
          </p>
          {!bloqueado && <p className="mt-0 mb-6 text-body text-ink-muted">O link vale para uma entrada só. Se a aba não abriu ou foi fechada, abra um novo acesso.</p>}
          <div className="flex flex-wrap justify-end gap-2">
            {bloqueado && (
              <Button variante="solido" onClick={() => reabrir.current?.()}>
                Abrir a conta da empresa
              </Button>
            )}
            <Button variante="quieto" onClick={() => { reabrir.current = null; setBloqueado(false); setAberto(null); abrir.reset(); }}>
              Abrir outro acesso
            </Button>
            <Link href={voltar} className="wl-btn wl-btn--solid">
              Voltar à empresa
            </Link>
          </div>
        </Panel>
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-[560px]">
      <form
        role="dialog"
        aria-label="Entrar como suporte"
        className="wl-panel flex flex-col gap-5"
        onSubmit={(ev) => {
          ev.preventDefault();
          if (pronto) abrir.mutate();
        }}
      >
        <div>
          <h1 className="text-title">Entrar como suporte</h1>
          <p className="mt-1 mb-0 text-caption text-ink-muted">na conta da {nome}</p>
        </div>

        <label className="wl-field wl-field--cheio">
          <span className="wl-field__label">Motivo</span>
          <textarea className="wl-input h-auto w-full resize-none pt-3" rows={3} maxLength={500} value={motivo} onChange={(ev) => setMotivo(ev.target.value)} required />
          <span className="wl-field__hint">Se houver, o número do chamado.</span>
        </label>

        <div className="wl-field">
          <span className="wl-field__label">Duração do acesso</span>
          <SegmentedControl rotulo="Duração" opcoes={DURACOES} valor={duracao} aoMudar={setDuracao} />
        </div>
        <div className="wl-field">
          <span className="wl-field__label">Permissão</span>
          <SegmentedControl rotulo="Permissão" opcoes={PERMISSOES} valor={permissao} aoMudar={setPermissao} />
        </div>

        <ul className="m-0 flex list-none flex-col gap-2 rounded-lg bg-surface-sunken p-4 text-caption text-ink-muted">
          {AVISOS.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>

        {abrir.isError && !(abrir.error instanceof ReconfirmacaoCancelada) && (
          <p role="alert" className="m-0 text-body text-critical-ink">
            {mensagemDoErro(abrir.error)}
          </p>
        )}

        <div className="flex flex-wrap justify-end gap-2">
          <Link href={voltar} className="wl-btn">
            Cancelar
          </Link>
          <Button type="submit" variante="solido" disabled={!pronto}>
            {abrir.isPending ? "Abrindo…" : `Entrar por ${texto}`}
          </Button>
        </div>
      </form>
    </div>
  );
}
