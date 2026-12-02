import type { ReactNode } from "react";
import "./vitrine.css";

// Site público da vitrine (T-483, ADR 0045): sem login, no subdomínio da empresa, renderizado no servidor a cada pedido.
// Cada página monta a própria casca (marca da empresa), porque a marca vem da resposta da API da página.
export const dynamic = "force-dynamic";

export default function LayoutDaVitrine({ children }: { children: ReactNode }) {
  return children;
}
