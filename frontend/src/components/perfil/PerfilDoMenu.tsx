"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { PerfilNoMenu } from "@/design-system";
import { perfilDaTela } from "@/lib/perfil";
import { useSessao } from "@/lib/sessao";

// Perfil no pé do menu (USR-10) com o componente do Design System. O nome, as iniciais, a foto e a linha de baixo vêm prontos em `eu.cartao`
// (a tela não monta o perfil nem a filial). No modo suporte o pé mostra o acesso e não abre Meu perfil (PLT-07).

export function PerfilDoMenu() {
  const { eu, sair } = useSessao();
  const rota = usePathname();

  if (eu.suporte) {
    return (
      <div className="wl-profile">
        <div className="wl-profile__me">
          <span className="wl-profile__av" aria-hidden="true">
            G
          </span>
          <span className="wl-profile__text">
            <span className="wl-profile__name">Suporte Giro</span>
            <span className="wl-profile__role">{eu.suporte.permissao === "ver_editar" ? "ver e editar" : "só ver"}</span>
          </span>
        </div>
      </div>
    );
  }

  const c = perfilDaTela(eu).cartao;
  return <PerfilNoMenu nome={c.nome} iniciais={c.iniciais} linha={c.linha} fotoUrl={c.foto_url} href="/perfil" ativo={rota === "/perfil"} aoSair={() => void sair()} componenteLink={Link} />;
}
