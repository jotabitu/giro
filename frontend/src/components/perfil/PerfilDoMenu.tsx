"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { PerfilNoMenu } from "@/design-system";
import { rotaDoPainel } from "@/lib/host-plataforma";
import { perfilDaTela } from "@/lib/perfil";
import { FonteDaEmpresa, FonteDoPainel, useFonte } from "./fonte";

// Perfil no pé do menu (USR-10) com o componente do Design System. O nome, as iniciais, a foto e a linha de baixo vêm prontos em `eu.cartao`
// (a tela não monta o perfil nem a filial). No modo suporte o pé mostra o acesso e não abre Meu perfil (PLT-07).

export function PerfilDoMenu() {
  return (
    <FonteDaEmpresa>
      <PerfilDoMenuDaFonte />
    </FonteDaEmpresa>
  );
}

/** O pé do menu do painel (`PLT-22`): avatar, nome e a função, sem filial; sem modo suporte. */
export function PerfilDoMenuDoPainel() {
  return (
    <FonteDoPainel>
      <PerfilDoMenuDaFonte />
    </FonteDoPainel>
  );
}

function PerfilDoMenuDaFonte() {
  const { eu, sair } = useFonte();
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
  // A barra no fim (`/perfil/`) e o `/plataforma` da página reescrita não mudam a rota (aria-current, QA do PR 888).
  const ativo = rotaDoPainel(rota).replace(/\/+$/, "") === "/perfil";
  return <PerfilNoMenu nome={c.nome} iniciais={c.iniciais} linha={c.linha} fotoUrl={c.foto_url} href="/perfil" ativo={ativo} aoSair={() => void sair()} componenteLink={Link} />;
}
