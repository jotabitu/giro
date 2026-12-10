"use client";

import { useQuery } from "@tanstack/react-query";
import { Check, Eye, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Icone, StatusBadge } from "@/design-system";
import { plataforma, type PlanoDoPainel } from "@/lib/api";
import { avisoDaLista, esquecerAvisoDaLista } from "@/lib/aviso-da-lista";
import { mensagemDoErro } from "@/lib/erros";
import { dinheiro } from "@/lib/formatos";
import { anualComMesesGratis, empresasDoPlano, enderecoDaCompra, limiteDoCartao, resumoDosPlanos } from "@/lib/planos-plataforma";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { Confirmacao } from "@/components/financeiro/Comuns";

// Referência: docs/telas/html/Plat-Planos-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "GET planos/" (PLT-11, PLT-21).
// Só o Dono (`pode.planos_e_precos`, PLT-09). Valor, anual, número de empresas e textos vêm da API; a tela não calcula preço.

export const CHAVE_DOS_PLANOS = ["plataforma", "planos", "lista"] as const;

/** As regras do teste e da mudança de plano, só para ler (texto fixo da tela de referência, CA-525-28). */
const REGRAS = [
  { rotulo: "Teste grátis", texto: "14 dias · sem cartão" },
  { rotulo: "Plano durante o teste", texto: "o escolhido na compra" },
  { rotulo: "Passou do limite", texto: "avisa em 90% · bloqueia novos cadastros em 100%" },
  { rotulo: "Mudança de plano", texto: "upgrade cobra a diferença proporcional · downgrade vale na próxima fatura" },
];

function CartaoDoPlano({ plano: p }: { plano: PlanoDoPainel }) {
  const escuro = p.destaque;
  const apoio = escuro ? "text-on-solid-muted" : "text-ink-muted";
  const anual = anualComMesesGratis(p.meses_cobrados_no_anual);
  const limites = [limiteDoCartao(p.limite_veiculos, "veículo", "veículos"), limiteDoCartao(p.limite_filiais, "filial", "filiais"), limiteDoCartao(p.limite_usuarios, "usuário", "usuários")];
  return (
    <article aria-label={p.nome} className={`flex min-w-0 flex-1 basis-[280px] flex-col gap-4 rounded-[28px] p-6 ${escuro ? "bg-solid text-on-solid" : "bg-surface text-ink"}`}>
      <div className="flex flex-wrap items-baseline gap-2">
        <h2 className="m-0 text-[22px] leading-7 font-semibold">{p.nome}</h2>
        <span className={`ml-auto text-caption ${apoio}`}>{empresasDoPlano(p.empresas_no_plano)}</span>
      </div>
      {/* Linha própria dos selos, com altura fixa: os cartões com e sem selo ficam alinhados. */}
      <div className="-mt-2 flex min-h-[26px] flex-wrap items-center gap-2">
        {p.destaque && (
          <StatusBadge tom="marca" compacto>
            Mais escolhido
          </StatusBadge>
        )}
        {!p.a_venda && (
          <StatusBadge tom="neutro" compacto>
            Fora da venda
          </StatusBadge>
        )}
      </div>
      <div>
        <span className="text-[36px] leading-10 font-semibold tracking-tight">{dinheiro(p.preco_mensal_centavos)}</span>
        <span className={apoio}> /mês</span>
        {anual && <div className={`text-caption ${apoio}`}>{anual}</div>}
      </div>
      <div className="grid grid-cols-3 gap-2 text-center">
        {limites.map((l) => (
          <div key={l.rotulo} className={`rounded-[14px] px-1 py-2.5 ${escuro ? "bg-[color-mix(in_srgb,var(--on-solid)_8%,transparent)]" : "bg-surface-sunken"}`}>
            <div className="font-semibold">{l.valor}</div>
            <div className={`text-caption ${apoio}`}>{l.rotulo}</div>
          </div>
        ))}
      </div>
      <ul className="m-0 flex list-none flex-col gap-2 p-0 text-body">
        {p.inclui.map((item) => (
          <li key={item} className="flex items-start gap-2">
            <Icone de={Check} />
            {item}
          </li>
        ))}
      </ul>
      <div className={`mt-auto flex gap-2 border-t pt-3 ${escuro ? "border-[color-mix(in_srgb,var(--on-solid)_12%,transparent)]" : "border-line"}`}>
        <Link href={`/planos/${p.id}/editar`} className={`wl-btn wl-btn--sm flex-1 justify-center ${escuro ? "bg-[color-mix(in_srgb,var(--on-solid)_12%,transparent)] text-on-solid" : ""}`} aria-label={`Editar ${p.nome}`}>
          Editar
        </Link>
        <Link href={`/planos/novo?de=${p.id}`} className={`wl-btn wl-btn--sm ${escuro ? "bg-transparent text-on-solid" : "wl-btn--quiet"}`} aria-label={`Duplicar ${p.nome}`}>
          Duplicar
        </Link>
      </div>
    </article>
  );
}

/** Planos e preços (`Plat-Planos`): os cartões dos planos, as regras só para ler e o caminho para criar, editar e duplicar. */
export function ListaDePlanos() {
  const router = useRouter();
  const { eu } = useSessaoDoPainel();
  const pode = eu.pode.planos_e_precos;
  const consulta = useQuery({ queryKey: CHAVE_DOS_PLANOS, queryFn: () => plataforma.listaDePlanos(), enabled: pode });
  const [aviso] = useState(() => avisoDaLista("/planos"));
  const [compra, setCompra] = useState<string | undefined>(undefined);

  // Quem não tem `planos_e_precos` (todas as funções, menos o Dono) volta ao início: a tela não mostra o que a API recusa.
  useEffect(() => {
    if (!pode) router.replace("/");
  }, [pode, router]);
  useEffect(() => esquecerAvisoDaLista("/planos"), []);
  useEffect(() => setCompra(enderecoDaCompra(window.location.host, window.location.protocol)), []);

  if (!pode) return null;
  const d = consulta.data;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-title md:text-display">Planos e preços</h1>
          <p className="mt-1.5 mb-0 text-body text-ink-muted">
            <span className="md:hidden">{d ? resumoDosPlanos(d.resultados) : "Planos"}</span>
            <span className="hidden md:inline">O que aparece na página de compra e o que cada empresa pode usar</span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a href={compra} target="_blank" rel="noopener noreferrer" className="wl-btn">
            <Icone de={Eye} />
            Ver página de compra
          </a>
          <Link href="/planos/novo" className="wl-btn wl-btn--solid">
            <Icone de={Plus} />
            Novo plano
          </Link>
        </div>
      </header>

      {aviso && <Confirmacao>{aviso}</Confirmacao>}

      {consulta.isError && (
        <p role="alert" className="rounded-lg bg-critical-soft p-4 text-body text-critical-ink">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && !consulta.isError && (
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando os planos…
        </p>
      )}

      {d && (
        <>
          <div className="flex flex-wrap items-stretch gap-4">
            {d.resultados.map((p) => (
              <CartaoDoPlano key={p.id} plano={p} />
            ))}
          </div>

          <section aria-label="Regras" className="wl-panel flex flex-col gap-1">
            <h2 className="m-0 mb-2 text-body font-semibold">Regras</h2>
            {REGRAS.map((r) => (
              <div key={r.rotulo} className="wl-kv">
                <span>{r.rotulo}</span>
                <span>{r.texto}</span>
              </div>
            ))}
            <p className="m-0 mt-3 text-caption text-ink-muted">Mudar o preço vale só para novas assinaturas. Quem já assina continua com o preço que contratou.</p>
          </section>
        </>
      )}
    </div>
  );
}
