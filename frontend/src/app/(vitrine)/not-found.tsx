import type { Metadata } from "next";
import Link from "next/link";
import { CascaDaVitrine, RodapeDoSite } from "@/components/vitrine/CascaDaVitrine";
import { METADADOS_NAO_ENCONTRADA } from "@/lib/vitrine/metadados";
import { lerCabecalho } from "@/lib/vitrine/servidor";

export const metadata: Metadata = METADADOS_NAO_ENCONTRADA;

/**
 * A página única de tudo que não abre no site (VEN-24, ADR 0045, item 4): o mesmo texto para código que não existe, veículo
 * fora do site, vitrine desligada e empresa sem o Completo. O botão "Ver veículos à venda" só aparece quando a API diz que a
 * vitrine abre. Sem resposta (empresa cancelada, host que não é de empresa), a mesma página sem logo e sem botão.
 */
export default async function NaoEncontrada() {
  const cab = await lerCabecalho();
  const corpo = (
    <section className="bloco nf">
      <h1>Página não encontrada</h1>
      <p>Não encontramos esta página. O veículo pode ter sido vendido ou saído do site.</p>
      {cab?.aberta && (
        <Link prefetch={false} className="btn btn--solido" href="/vitrine#lista">
          Ver veículos à venda
        </Link>
      )}
    </section>
  );
  if (cab) {
    return (
      <CascaDaVitrine empresa={cab.empresa} semNavegacao>
        {corpo}
      </CascaDaVitrine>
    );
  }
  return (
    <div className="vitrine">
      <div className="site">
        {corpo}
        <RodapeDoSite />
      </div>
    </div>
  );
}
