"use client";

import { ExternalLink } from "lucide-react";
import { Icone, LigaDesliga } from "@/design-system";
import type { FaixaDaVitrine as Faixa } from "@/lib/api";

// Faixa escura com o estado do site (VEN-22): publicado ou fora do ar, o endereço, quantos aparecem e a chave "Site publicado".
// Só gerente e administrador, só com o plano Completo: a API manda o bloco `vitrine` ou não. Textos e números vêm dela.

// A chave sobre a faixa escura (Veiculos-A-Venda-Desktop): trilho apagado desligada, cor da marca ligada.
const CHAVE =
  "[&_.wl-toggle]:bg-on-solid-muted [&_.wl-toggle::after]:bg-on-solid [&_.wl-toggle[aria-checked='true']]:bg-brand [&_.wl-toggle[aria-checked='true']::after]:bg-on-brand";

export function FaixaDaVitrine({ faixa, ocupado, aoPublicar }: { faixa: Faixa; ocupado: boolean; aoPublicar: (publicada: boolean) => void }) {
  return (
    <section aria-label="Estado do site" className="flex flex-wrap items-center justify-between gap-4 rounded-xl bg-solid p-6 text-on-solid">
      <div className="flex min-w-0 flex-col gap-1">
        <div className="flex items-center gap-2 text-[18px] font-semibold">
          <span aria-hidden="true" className={`size-[10px] rounded-full ${faixa.publicada ? "bg-success" : "bg-on-solid-muted"}`} />
          {faixa.titulo_faixa}
        </div>
        <div className="wl-mono break-words text-body text-on-solid-muted">{faixa.endereco}</div>
        <div className="text-body text-on-solid-muted">{faixa.texto}</div>
      </div>
      <div className="flex flex-wrap items-center gap-4">
        <a href={faixa.url} target="_blank" rel="noreferrer" className="wl-btn wl-btn--sm !h-11 whitespace-nowrap no-underline">
          Ver site
          <Icone de={ExternalLink} />
          <span className="wl-sr-only"> (abre em outra aba)</span>
        </a>
        <div className={`flex items-center gap-2.5 text-body ${CHAVE}`}>
          <span aria-hidden="true">Site publicado</span>
          <LigaDesliga ligado={faixa.publicada} aoMudar={aoPublicar} rotulo="Site publicado" desabilitado={!faixa.acoes.publicar || ocupado} />
        </div>
      </div>
    </section>
  );
}
