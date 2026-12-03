import type { CSSProperties, ReactNode } from "react";
import Link from "next/link";
import { MARCA_PADRAO, hexValido, variaveisDaMarca } from "@/design-system";
import type { CabecalhoDaVitrine, WhatsappDaVitrine } from "@/lib/vitrine/tipos";
import { BotaoWhatsapp } from "./BotaoWhatsapp";

/** Cor da empresa nos tokens do white label (--brand, --on-brand, --brand-soft); cor ausente ou inválida cai na padrão. */
export function estiloDaMarca(cor: string | null | undefined): CSSProperties {
  return variaveisDaMarca(cor && hexValido(cor) ? cor : MARCA_PADRAO) as unknown as CSSProperties;
}

/** O logo vem de /api/marca/logo/ da própria empresa: usa só o caminho, na mesma origem do site. */
export function caminhoDoLogo(url: string | null): string | null {
  if (!url) return null;
  try {
    const u = new URL(url, "http://giro.local");
    return `${u.pathname}${u.search}`;
  } catch {
    return null;
  }
}

function iniciais(nome: string): string {
  return nome
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p.charAt(0).toUpperCase())
    .join("");
}

export function MarcaDaEmpresa({ empresa }: { empresa: { nome_exibicao: string; logo_url: string | null } }) {
  const logo = caminhoDoLogo(empresa.logo_url);
  return (
    <Link prefetch={false} className="cab__marca" href="/vitrine">
      <span className="cab__logo" aria-hidden="true">
        {logo ? (
          // eslint-disable-next-line @next/next/no-img-element -- logo servido pela API: sempre <img>, nunca inline
          <img src={logo} alt="" width={40} height={40} />
        ) : (
          iniciais(empresa.nome_exibicao)
        )}
      </span>
      <span className="cab__nome">{empresa.nome_exibicao}</span>
    </Link>
  );
}

/** Com a vitrine fechada e na "não encontrada", a API manda `rodape` null: sem razão social nem CNPJ. */
export function RodapeDoSite({ rodape }: { rodape?: string | null }) {
  return (
    <footer className="rod">
      <span>{rodape}</span>
      {/* A marca Giro só aqui, por SVG (white label). */}
      <span className="rod__giro" aria-label="Tecnologia Giro">
        <span aria-hidden="true">Tecnologia</span>
        {/* eslint-disable-next-line @next/next/no-img-element -- logo do kit de marca, sempre por SVG */}
        <img src="/marca/giro-horizontal-fundo.svg" alt="" width={65} height={24} />
      </span>
    </footer>
  );
}

/** Cabeçalho, marca e rodapé das páginas do site. A cor, o logo e o nome são da empresa; nada é da marca Giro, fora o rodapé. */
export function CascaDaVitrine({ empresa, whatsapp, semNavegacao, children }: { empresa: CabecalhoDaVitrine["empresa"]; whatsapp?: WhatsappDaVitrine; semNavegacao?: boolean; children: ReactNode }) {
  return (
    <div className="vitrine" style={estiloDaMarca(empresa.cor_marca)}>
      <div className="site">
        <header className="cab">
          <MarcaDaEmpresa empresa={empresa} />
          {!semNavegacao && (
            <nav className="cab__nav" aria-label="Principal">
              <Link prefetch={false} href="/vitrine#lista" aria-current="page">
                Veículos à venda
              </Link>
              <Link prefetch={false} href="/vitrine#contato">Contato</Link>
            </nav>
          )}
          {whatsapp && <BotaoWhatsapp whatsapp={whatsapp} />}
        </header>
        {children}
        <RodapeDoSite rodape={empresa.rodape} />
      </div>
    </div>
  );
}
