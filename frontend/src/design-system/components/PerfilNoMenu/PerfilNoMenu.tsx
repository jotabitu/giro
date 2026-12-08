import { LogOut } from "lucide-react";
import type { ComponentType, ReactNode } from "react";
import { Icone } from "../../Icone";

export type PerfilNoMenuProps = {
  /** Nome inteiro, como a pessoa escreveu em Meu perfil (`cartao.nome`). Vai inteiro no aria-label. */
  nome: string;
  iniciais: string;
  /** Linha de baixo pronta da API (`cartao.linha`): "Administradora · Filial Centro". */
  linha: string;
  fotoUrl?: string | null;
  /** Rota de Meu perfil. */
  href: string;
  /** Estamos em Meu perfil: aria-current="page" e fundo fixo. */
  ativo?: boolean;
  /** Sair da conta. Com `aoSair` vira botão (encerra a sessão pela API); com `hrefSair`, link. Sem confirmação. */
  aoSair?: () => void;
  hrefSair?: string;
  componenteLink?: ComponentType<{ href: string; className?: string; "aria-current"?: "page"; "aria-label"?: string; children?: ReactNode }> | "a";
};

/** Perfil no pé da `Sidebar`: avatar com ponto de sessão ativa, nome, linha de perfil e filial, e o ícone de sair. */
export function PerfilNoMenu({ nome, iniciais, linha, fotoUrl, href, ativo, aoSair, hrefSair, componenteLink: Link = "a" }: PerfilNoMenuProps) {
  return (
    <div className="wl-profile">
      <Link href={href} className="wl-profile__me" aria-current={ativo ? "page" : undefined} aria-label={`Meu perfil: ${nome}`}>
        <span className="wl-profile__av" aria-hidden="true">
          {fotoUrl ? (
            // eslint-disable-next-line @next/next/no-img-element -- link assinado de 15 min da API (USR-15)
            <img src={fotoUrl} alt="" />
          ) : (
            iniciais
          )}
        </span>
        <span className="wl-profile__text">
          <span className="wl-profile__name">{nome}</span>
          <span className="wl-profile__role">{linha}</span>
        </span>
      </Link>
      {aoSair ? (
        <button type="button" className="wl-profile__out" aria-label="Sair da conta" onClick={aoSair}>
          <Icone de={LogOut} />
        </button>
      ) : hrefSair ? (
        <a className="wl-profile__out" href={hrefSair} aria-label="Sair da conta">
          <Icone de={LogOut} />
        </a>
      ) : null}
    </div>
  );
}
