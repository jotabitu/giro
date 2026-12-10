"use client";

import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { Avatar, Icone } from "@/design-system";
import { perfilDaTela } from "@/lib/perfil";
import { FonteDaEmpresa, FonteDoPainel, useFonte } from "./fonte";

/** O mesmo cartão do pé do menu, no topo de Mais no celular, e abre Meu perfil (USR-10). No modo suporte não abre nada (PLT-07). */
export function CartaoDoPerfilEmMais() {
  return (
    <FonteDaEmpresa>
      <CartaoDaFonte />
    </FonteDaEmpresa>
  );
}

/** O mesmo cartão no menu do celular do painel (`PLT-22`). */
export function CartaoDoPerfilDoPainel() {
  return (
    <FonteDoPainel>
      <CartaoDaFonte />
    </FonteDoPainel>
  );
}

function CartaoDaFonte() {
  const { eu } = useFonte();
  if (eu.suporte) {
    return (
      <div className="flex items-center gap-3 rounded-xl bg-surface p-4">
        <span className="wl-logo-slot rounded-full" aria-hidden="true">
          G
        </span>
        <div className="min-w-0 flex-1">
          <div className="text-body-strong">Suporte Giro</div>
          <div className="text-caption text-ink-muted">{eu.suporte.permissao === "ver_editar" ? "ver e editar" : "só ver"}</div>
        </div>
      </div>
    );
  }
  const c = perfilDaTela(eu).cartao;
  return (
    <Link href="/perfil" aria-label={`Meu perfil: ${c.nome}`} className="flex min-h-[72px] items-center gap-3 rounded-xl bg-surface p-4">
      <Avatar iniciais={c.iniciais} fotoUrl={c.foto_url} />
      <div className="min-w-0 flex-1">
        <div className="truncate text-body-strong">{c.nome}</div>
        <div className="truncate text-caption text-ink-muted">{c.linha}</div>
      </div>
      <Icone de={ChevronRight} className="text-ink-muted" />
    </Link>
  );
}
