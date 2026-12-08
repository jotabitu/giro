"use client";

import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Icone } from "@/design-system";
import type { FotoDaVitrine } from "@/lib/vitrine/tipos";
import { FotoDoVeiculo, SemFoto } from "./Foto";

/** As fotos da galeria do veículo, a capa primeiro, para passar uma a uma. O número da foto é só da posição na tela. */
export function Galeria({ fotos, tipo, titulo }: { fotos: FotoDaVitrine[]; tipo: string; titulo: string }) {
  const [i, setI] = useState(0);
  if (fotos.length === 0) {
    return (
      <div className="fotos">
        <div className="foto foto--p">
          <SemFoto tipo={tipo} />
        </div>
      </div>
    );
  }
  const varias = fotos.length > 1;
  const foto = fotos[i] ?? fotos[0];
  const anterior = () => setI((n) => (n - 1 + fotos.length) % fotos.length);
  const proxima = () => setI((n) => (n + 1) % fotos.length);
  return (
    <div className="fotos">
      <div className="foto foto--p">
        <FotoDoVeiculo foto={foto} tamanho="grande" tipo={tipo} descricao={`${titulo}, foto ${i + 1}`} />
        {varias && <span className="wl-badge wl-badge--sm sel">{`Foto ${i + 1} de ${fotos.length}`}</span>}
      </div>
      {varias && (
        <div className="fotos__nav">
          <button className="btn btn--suave btn--sm" type="button" aria-label="Foto anterior" onClick={anterior}>
            <Icone de={ChevronLeft} />
          </button>
          <div className="fotos__mini">
            {fotos.map((f, n) => (
              <button key={f.cartao} type="button" className="mini" aria-label={`Ver foto ${n + 1}`} aria-current={n === i ? "true" : undefined} onClick={() => setI(n)}>
                {/* eslint-disable-next-line @next/next/no-img-element -- rota da API com redirecionamento assinado */}
                <img src={f.cartao} alt="" loading="lazy" decoding="async" />
              </button>
            ))}
          </div>
          <button className="btn btn--suave btn--sm" type="button" aria-label="Próxima foto" onClick={proxima}>
            <Icone de={ChevronRight} />
          </button>
        </div>
      )}
    </div>
  );
}
