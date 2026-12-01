"use client";

import { Camera } from "lucide-react";
import { Icone, LigaDesliga } from "@/design-system";
import type { CartaoDoMostruario as Cartao } from "@/lib/api";
import { dinheiro, placa as placaFormatada } from "@/lib/formatos";

// Cartão da grade "Veículos à venda" (VEN-20 a VEN-22). Referência: Vitrine-Desktop e -Mobile.
// Tudo que aparece ou trava vem de `acoes` e `vitrine`, que a API manda por perfil e plano; a tela não decide.

export type AcoesDoCartaoNaTela = {
  aoEscolher: (c: Cartao, escolhido: boolean) => void;
  aoMostrar: (c: Cartao) => void;
  aoEnviarLink: (c: Cartao) => void;
  aoBaixarPdf: (c: Cartao) => void;
  aoLigarNoSite: (c: Cartao, ligar: boolean) => void;
  aoDestacar: (c: Cartao) => void;
};

const BOTAO = "wl-btn !h-11 flex-1 justify-center !px-3 text-[14px]";

export function CartaoDoMostruario({ c, escolhido, ocupado, ...a }: { c: Cartao; escolhido: boolean; ocupado: boolean } & AcoesDoCartaoNaTela) {
  const link = c.acoes.enviar_link;
  const noSite = c.acoes.no_site;
  const destacar = c.acoes.destacar;
  const comControles = noSite !== undefined || destacar !== undefined;
  const emDestaque = c.vitrine?.destaque === true;
  const foraDoSite = comControles && c.vitrine !== undefined && !c.vitrine.no_site;
  const selo = emDestaque ? "Destaque" : foraDoSite ? "Fora do site" : null;
  const motivoDoLink = link && !link.permitido ? link.motivo : null;
  const motivoDoControle = [noSite, destacar].find((x) => x && !x.permitido)?.motivo ?? null;

  return (
    <article className={`flex flex-col gap-3 rounded-lg bg-surface-sunken p-3 ${escolhido ? "shadow-[0_0_0_2px_var(--ink)]" : ""}`} aria-label={`${c.marca_modelo} ${c.placa}`}>
      <div className="relative h-[170px] overflow-hidden rounded-md bg-surface">
        {selo && <span className={`absolute left-[10px] top-[10px] z-[2] rounded-pill px-3 py-1 text-[13px] font-medium ${emDestaque ? "bg-solid text-on-solid" : "bg-surface-sunken text-ink"}`}>{selo}</span>}
        <label className="absolute right-2 top-2 z-[2] flex min-h-[32px] cursor-pointer items-center gap-1.5 rounded-pill bg-surface px-[10px] py-1.5 text-[13px] shadow-[0_0_0_1px_var(--line)]">
          <input type="checkbox" className="m-0 size-[18px]" checked={escolhido} onChange={(e) => a.aoEscolher(c, e.target.checked)} />
          Escolher
          <span className="wl-sr-only"> {c.marca_modelo}</span>
        </label>
        {c.capa?.url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={c.capa.url} alt={`${c.marca_modelo}, foto de capa`} className="size-full object-contain px-3 pb-2 pt-9" />
        ) : (
          <div className="grid size-full place-items-center content-center gap-1 text-body font-medium text-ink-muted">
            <Icone de={Camera} />
            <span>Sem foto</span>
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-end justify-between gap-x-2 gap-y-1 px-1.5">
        <div className="min-w-0">
          <h3 className="m-0 text-[17px] font-semibold leading-[22px]">{c.marca_modelo}</h3>
          <div className="text-body text-ink-muted">
            <span className="wl-mono">{placaFormatada(c.placa)}</span> · {c.ano_modelo} · <span className="whitespace-nowrap">{c.km_texto}</span>
          </div>
        </div>
        <div className="whitespace-nowrap text-[20px] font-semibold leading-6 tracking-[-0.02em]">{c.valor_venda_centavos === null ? "—" : dinheiro(c.valor_venda_centavos)}</div>
      </div>

      <div className="flex flex-wrap gap-1.5">
        <button type="button" className="wl-btn wl-btn--solid !h-11 w-full justify-center text-[14px]" onClick={() => a.aoMostrar(c)} disabled={!c.acoes.mostrar_ao_cliente}>
          Mostrar ao cliente
        </button>
        {link && (
          <button type="button" className={BOTAO} onClick={() => a.aoEnviarLink(c)} disabled={!link.permitido || ocupado} aria-describedby={motivoDoLink ? `motivo-link-${c.id}` : undefined}>
            Enviar link
          </button>
        )}
        <button type="button" className={BOTAO} onClick={() => a.aoBaixarPdf(c)} disabled={!c.acoes.pdf || ocupado}>
          PDF
        </button>
      </div>
      {motivoDoLink && (
        <p id={`motivo-link-${c.id}`} className="m-0 px-1.5 text-caption text-ink-muted">
          {motivoDoLink}
        </p>
      )}

      {comControles && (
        <div className="flex flex-col gap-1.5 border-t border-line px-1.5 pt-2.5">
          <div className="flex items-center justify-between gap-2">
            {destacar && (
              <button
                type="button"
                className={`wl-btn wl-btn--sm whitespace-nowrap ${emDestaque ? "wl-btn--solid" : ""}`}
                aria-pressed={emDestaque}
                disabled={!destacar.permitido || ocupado}
                onClick={() => a.aoDestacar(c)}
              >
                {emDestaque ? "Em destaque" : "Destacar"}
              </button>
            )}
            {noSite && (
              <span className="ml-auto flex items-center gap-2 text-body">
                No site
                <LigaDesliga ligado={c.vitrine?.no_site === true} aoMudar={(ligar) => a.aoLigarNoSite(c, ligar)} rotulo={`Mostrar ${c.marca_modelo} ${c.placa} no site`} desabilitado={!noSite.permitido || ocupado} />
              </span>
            )}
          </div>
          {motivoDoControle && <p className="m-0 text-caption text-ink-muted">{motivoDoControle}</p>}
        </div>
      )}
    </article>
  );
}
