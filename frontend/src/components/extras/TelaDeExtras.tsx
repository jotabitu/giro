"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button, Icone, SegmentedControl } from "@/design-system";
import { precos as api, type ExtraDePreco } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dinheiro } from "@/lib/formatos";
import { ROTULO_DA_COBRANCA } from "@/lib/precos";
import { useSessao } from "@/lib/sessao";
import { DialogoDoExtra } from "./DialogoDoExtra";

// Referência: docs/telas/html/Extras-Desktop.dc.html e Extras-Mobile.dc.html (T-522, ADR 0043).
// A antiga tela de Tabelas de preço ficou só com os extras: o preço mora em cada veículo, e as regras de cobrança, em "Regras desta moto" (VEI-14).

type Situacao = "ativos" | "desativados";
const SITUACOES = [
  { valor: "ativos", rotulo: "Ativos" },
  { valor: "desativados", rotulo: "Desativados" },
] as const;

/** Administração › Extras (LOC-02): capacete, baú e o que mais a locadora cobra junto com a locação. */
export function TelaDeExtras() {
  const { eu } = useSessao();
  const cliente = useQueryClient();
  const [situacao, setSituacao] = useState<Situacao>("ativos");
  const [dialogo, setDialogo] = useState<{ extra: ExtraDePreco | null } | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  const consulta = useQuery({ queryKey: ["precos", "extras", "todos"], queryFn: () => api.extras(), enabled: eu.pode.administracao });
  const desativar = useMutation({
    mutationFn: (id: number) => api.desativarExtra(id),
    onSuccess: async () => {
      await cliente.invalidateQueries({ queryKey: ["precos", "extras"] });
      setAviso("Extra desativado. Ele sai da escolha em locações novas.");
    },
  });

  if (!eu.pode.administracao)
    return (
      <p role="alert" className="rounded-lg bg-warning-soft p-4 text-body text-warning-ink">
        Só o administrador mexe nos extras.
      </p>
    );

  const lista = (consulta.data ?? []).filter((e) => e.ativo === (situacao === "ativos"));

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end gap-4">
        <Link href="/admin/configuracoes" aria-label="Voltar" className="wl-icon-btn size-11 md:hidden">
          <Icone de={ArrowLeft} />
        </Link>
        <div className="min-w-0 flex-[1_1_100%] md:flex-1">
          <div className="text-caption text-ink-muted md:text-body">Administração</div>
          <h1 className="text-title md:mt-1.5 md:text-display">Extras</h1>
          <p className="m-0 mt-1.5 text-body text-ink-muted">Itens que a locadora cobra junto com a locação. Mudanças valem só para locações novas.</p>
        </div>
        <div className="flex flex-wrap gap-2 md:ml-auto">
          <Button variante="solido" icone={<Icone de={Plus} />} onClick={() => setDialogo({ extra: null })}>
            Novo extra
          </Button>
        </div>
      </header>

      {aviso && (
        <p role="status" className="rounded-lg bg-success-soft p-4 text-body text-success-ink">
          {aviso}
        </p>
      )}

      <section className="wl-panel" aria-label="Extras da locação">
        <div className="wl-panel__head flex-wrap gap-3">
          <h2 className="wl-panel__title">Extras da locação</h2>
          <div className="w-full md:w-auto max-w-full [&_.wl-seg]:max-w-full [&_.wl-seg_button]:whitespace-nowrap [&_.wl-seg_button]:px-3 md:[&_.wl-seg_button]:px-[18px]">
            <SegmentedControl rotulo="Situação" opcoes={SITUACOES} valor={situacao} aoMudar={setSituacao} />
          </div>
        </div>

        {consulta.isPending && (
          <p className="text-body text-ink-muted" aria-busy="true">
            Carregando…
          </p>
        )}
        {consulta.isError && (
          <p role="alert" className="rounded-lg bg-warning-soft p-4 text-body text-warning-ink">
            {mensagemDoErro(consulta.error)}
          </p>
        )}
        {desativar.isError && (
          <p role="alert" className="rounded-lg bg-critical-soft p-4 text-body text-critical-ink">
            {mensagemDoErro(desativar.error)}
          </p>
        )}
        {consulta.isSuccess && lista.length === 0 && (
          <p role="note" className="wl-note m-0">
            {situacao === "ativos" ? "Nenhum extra cadastrado." : "Nenhum extra desativado."}
          </p>
        )}

        {lista.length > 0 && (
          <ul className="m-0 list-none p-0">
            {lista.map((e) => (
              <li key={e.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line py-3.5 last:border-b-0">
                <div className="min-w-0 flex-[1_1_220px]">
                  <div className="font-medium">{e.nome}</div>
                  <small className="block text-caption text-ink-muted md:hidden">{ROTULO_DA_COBRANCA[e.cobranca]}</small>
                </div>
                <span className="wl-mono md:flex-[0_0_112px]">{dinheiro(e.valor_centavos)}</span>
                <span className="hidden text-body md:block md:flex-[0_0_128px]">{ROTULO_DA_COBRANCA[e.cobranca]}</span>
                {e.ativo && (
                  <div className="ml-auto flex gap-1">
                    <Button compacto variante="quieto" aria-label={`Editar ${e.nome}`} onClick={() => setDialogo({ extra: e })}>
                      Editar
                    </Button>
                    <Button compacto variante="quieto" aria-label={`Desativar ${e.nome}`} disabled={desativar.isPending} onClick={() => desativar.mutate(e.id)}>
                      Desativar
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}

        <p className="m-0 mt-3 text-caption text-ink-muted">Mudar o valor vale só para locações novas. As locações que já têm o extra seguem como estão.</p>
      </section>

      {dialogo && (
        <DialogoDoExtra
          extra={dialogo.extra}
          aoFechar={() => setDialogo(null)}
          aoConcluir={(texto) => {
            setDialogo(null);
            setAviso(texto);
          }}
        />
      )}
    </div>
  );
}
