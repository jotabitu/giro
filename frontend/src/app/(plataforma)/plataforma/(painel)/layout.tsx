"use client";

import type { ReactNode } from "react";
import { CascaDaPlataforma } from "@/components/plataforma/CascaDaPlataforma";
import { SessaoDoPainelProvider } from "@/lib/sessao-plataforma";

/** Tudo do painel que pede login: a sessão do painel (separada da da empresa) e a moldura com o menu e os contadores. */
export default function LayoutDoPainel({ children }: { children: ReactNode }) {
  return (
    <SessaoDoPainelProvider>
      <CascaDaPlataforma>{children}</CascaDaPlataforma>
    </SessaoDoPainelProvider>
  );
}
