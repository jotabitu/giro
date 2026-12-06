"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Lock } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Aviso, Button, Dialogo, Icone, LigaDesliga } from "@/design-system";
import { regrasDeNegocio, type RegraDeNegocio, type RegrasDeNegocio as Regras } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { CHAVE_DOS_TIPOS } from "@/lib/tipos-de-locacao";

// Referência: docs/telas/html/Admin-RegrasNegocio-Desktop.dc.html e Admin-RegrasNegocio-Mobile.dc.html (T-523, LOC-18).
// Subtítulo, aviso do suporte, textos da chave, da confirmação e do sucesso vêm da API.

/** A confirmação de desligar, com os textos da API. "Continuar ligada" fecha sem mudar nada. */
export function ConfirmarDesligar({ regra, ocupado, aoConfirmar, aoFechar }: { regra: RegraDeNegocio; ocupado: boolean; aoConfirmar: () => void; aoFechar: () => void }) {
  const d = regra.desligar;
  return (
    <Dialogo
      aberto
      aoFechar={aoFechar}
      titulo={d.titulo}
      descricao={d.texto}
      acoes={
        <>
          <Button variante="quieto" onClick={aoFechar}>
            {d.cancelar}
          </Button>
          <Button variante="solido" disabled={ocupado} onClick={aoConfirmar}>
            {d.confirmar}
          </Button>
        </>
      }
    />
  );
}

export function Chaves({ regras }: { regras: Regras }) {
  const cliente = useQueryClient();
  const [desligando, setDesligando] = useState<RegraDeNegocio | null>(null);
  const mudar = useMutation({
    mutationFn: (ligada: boolean) => regrasDeNegocio.mudar({ locacao_compra: ligada }),
    onSuccess: async (novas) => {
      cliente.setQueryData(["regras-de-negocio"], novas);
      // O resumo do cartão, os tipos da Nova locação e a "Modalidade" da Nova venda mudam junto.
      await Promise.all([["configuracoes"], [...CHAVE_DOS_TIPOS], ["vendas-modalidades"]].map((queryKey) => cliente.invalidateQueries({ queryKey })));
    },
    onSettled: () => setDesligando(null),
  });

  return (
    <div className="flex max-w-[720px] flex-col gap-4">
      {regras.aviso && <Aviso>{regras.aviso}</Aviso>}
      {mudar.data?.mensagem && (
        <p role="status" className="wl-note wl-note--info m-0">
          {mudar.data.mensagem}
        </p>
      )}
      {mudar.isError && <Aviso tom="critico">{mensagemDoErro(mudar.error)}</Aviso>}
      {regras.regras.map((r) => (
        <section key={r.chave} className="wl-panel flex items-start gap-4" aria-label={r.titulo}>
          <div className="min-w-0 flex-1">
            <h2 className="m-0 text-body font-semibold">{r.titulo}</h2>
            <p className="m-0 mt-1 text-[14px] leading-5 text-ink-muted">{r.explicacao}</p>
          </div>
          <LigaDesliga
            ligado={r.ligada}
            rotulo={r.titulo}
            desabilitado={!regras.pode_mudar || mudar.isPending}
            aoMudar={(ligar) => {
              mudar.reset();
              if (ligar) mudar.mutate(true);
              else setDesligando(r);
            }}
          />
        </section>
      ))}
      {desligando && <ConfirmarDesligar regra={desligando} ocupado={mudar.isPending} aoConfirmar={() => mudar.mutate(false)} aoFechar={() => setDesligando(null)} />}
    </div>
  );
}

/** Administração › Configurações › Regras de negócio (LOC-18). Quem não é administrador para na guarda de rota. */
export function RegrasDeNegocio() {
  const consulta = useQuery({ queryKey: ["regras-de-negocio"], queryFn: () => regrasDeNegocio.obter(), retry: false });
  return (
    <div className="flex flex-col gap-6">
      <header className="flex items-center gap-3 md:items-end md:gap-4">
        <Link href="/admin/configuracoes" aria-label="Voltar" className="wl-icon-btn wl-icon-btn--sm size-11 shrink-0 md:hidden">
          <Icone de={ArrowLeft} />
        </Link>
        <div className="min-w-0 flex-1">
          <div className="text-caption text-ink-muted md:text-body">
            <span className="md:hidden">Configurações</span>
            <span className="hidden md:inline">
              <span className="mr-1 inline-flex align-[-2px]">
                <Icone de={Lock} />
              </span>
              Administração /{" "}
              <Link href="/admin/configuracoes" className="underline">
                Configurações
              </Link>
            </span>
          </div>
          <h1 className="text-title md:mt-1.5 md:text-display">Regras de negócio</h1>
          {consulta.data && <p className="mt-1.5 hidden text-body text-ink-muted md:block">{consulta.data.subtitulo}</p>}
        </div>
      </header>
      {consulta.data && <p className="m-0 text-body text-ink-muted md:hidden">{consulta.data.subtitulo}</p>}
      {consulta.isError && (
        <p role="alert" className="text-body">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando as regras…
        </p>
      )}
      {consulta.data && <Chaves regras={consulta.data} />}
    </div>
  );
}
