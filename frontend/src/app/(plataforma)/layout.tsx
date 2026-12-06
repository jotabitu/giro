import type { Metadata } from "next";
import type { ReactNode } from "react";

// Painel da plataforma (ADR 0046, item 1): fora dos buscadores e sem mandar o endereço a quem recebe um clique.
// O robots.txt e os cabeçalhos X-Robots-Tag, Referrer-Policy e frame-ancestors são da borda e do robots.ts; este é o reforço da página.
export const metadata: Metadata = {
  robots: { index: false, follow: false, nocache: true },
  referrer: "no-referrer",
};

export default function LayoutDaPlataforma({ children }: { children: ReactNode }) {
  return children;
}
