import type { FotoDaVitrine } from "@/lib/vitrine/tipos";

/** Espaço da foto sem imagem: o veículo só entra no site com capa (VEN-22), mas a tela não quebra se ela faltar. */
export function SemFoto({ tipo }: { tipo: string }) {
  return (
    <div className="ph">
      {tipo === "carro" ? (
        <svg viewBox="0 0 160 100" className="ph__svg" aria-hidden="true">
          <path d="M14 70 V56 Q14 50 22 48 L42 44 L58 26 H104 L124 44 L142 48 Q148 50 148 56 V70 Z" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinejoin="round" />
          <circle cx="42" cy="72" r="12" fill="var(--surface-sunken)" stroke="currentColor" strokeWidth="2.5" />
          <circle cx="120" cy="72" r="12" fill="var(--surface-sunken)" stroke="currentColor" strokeWidth="2.5" />
        </svg>
      ) : (
        <svg viewBox="0 0 160 100" className="ph__svg" aria-hidden="true">
          <circle cx="38" cy="68" r="17" fill="none" stroke="currentColor" strokeWidth="2.5" />
          <circle cx="122" cy="68" r="17" fill="none" stroke="currentColor" strokeWidth="2.5" />
          <path d="M38 68 L62 38 H92 L122 68 M62 38 L74 68 H104 M92 38 L98 26 H112" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
    </div>
  );
}

/** A foto vem de uma rota da API que confere a vitrine a cada pedido (302 para a variante), por isso é sempre <img>. */
export function FotoDoVeiculo({ foto, tamanho, tipo, descricao }: { foto: FotoDaVitrine | null | undefined; tamanho: "cartao" | "grande"; tipo: string; descricao: string }) {
  if (!foto) return <SemFoto tipo={tipo} />;
  // eslint-disable-next-line @next/next/no-img-element -- rota da API com redirecionamento assinado de 120 s: não passa pelo otimizador do Next
  return <img src={foto[tamanho]} alt={descricao} loading="lazy" decoding="async" />;
}
