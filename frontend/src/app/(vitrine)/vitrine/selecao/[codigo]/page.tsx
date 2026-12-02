import type { Metadata } from "next";
import Link from "next/link";
import { CascaDaVitrine } from "@/components/vitrine/CascaDaVitrine";
import { BotaoWhatsapp } from "@/components/vitrine/BotaoWhatsapp";
import { CartaoDoVeiculo } from "@/components/vitrine/CartaoDoVeiculo";
import { METADADOS_NAO_ENCONTRADA, metadadosDaPagina } from "@/lib/vitrine/metadados";
import { dadosOuNaoEncontrada, lerSelecao } from "@/lib/vitrine/servidor";

export const dynamic = "force-dynamic";

type Props = { params: Promise<{ codigo: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { codigo } = await params;
  const l = await lerSelecao(codigo);
  return l.tipo === "ok" ? metadadosDaPagina(l.dados.metadados) : METADADOS_NAO_ENCONTRADA;
}

/** A seleção que o vendedor mandou (VEN-21): só os veículos que seguem à venda e no site, sem indexação. */
export default async function PaginaDaSelecao({ params }: Props) {
  const { codigo } = await params;
  const p = dadosOuNaoEncontrada(await lerSelecao(codigo));
  return (
    <CascaDaVitrine empresa={p.empresa}>
      <section className="bloco">
        <div className="selhead">
          <h1>{p.titulo}</h1>
          <div className="lbl">{p.empresa.nome_exibicao}</div>
        </div>
        <div className="acoes">
          <BotaoWhatsapp whatsapp={p.whatsapp} />
          <Link prefetch={false} className="btn btn--suave" href="/vitrine#lista">
            Ver veículos à venda
          </Link>
        </div>
        {p.vazia ? (
          <div className="vazio">
            <p>{p.vazia.texto}</p>
            <a className="btn btn--solido" href={p.vazia.caminho}>
              {p.vazia.botao}
            </a>
          </div>
        ) : (
          <div className="grade">
            {p.veiculos.map((v) => (
              <CartaoDoVeiculo key={v.codigo} veiculo={v} comWhatsapp />
            ))}
          </div>
        )}
      </section>
    </CascaDaVitrine>
  );
}
