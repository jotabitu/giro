import type { Metadata } from "next";
import Link from "next/link";
import { permanentRedirect } from "next/navigation";
import { BotaoWhatsapp } from "@/components/vitrine/BotaoWhatsapp";
import { BlocoDeContato } from "@/components/vitrine/Blocos";
import { CascaDaVitrine } from "@/components/vitrine/CascaDaVitrine";
import { Galeria } from "@/components/vitrine/Galeria";
import { PlacaFinal } from "@/components/vitrine/texto";
import { METADADOS_NAO_ENCONTRADA, metadadosDaPagina } from "@/lib/vitrine/metadados";
import { dadosOuNaoEncontrada, lerVeiculo } from "@/lib/vitrine/servidor";
import { codigoDoSlug, ehCaminhoCanonico, slugLimpo } from "@/lib/vitrine/slug";

export const dynamic = "force-dynamic";

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const l = await lerVeiculo(codigoDoSlug(slugLimpo(slug)));
  return l.tipo === "ok" ? metadadosDaPagina(l.dados.metadados) : METADADOS_NAO_ENCONTRADA;
}

export default async function PaginaDoVeiculo({ params }: Props) {
  const { slug } = await params;
  // A API resolve só pelo código; o prefixo nunca é consultado (VEN-24).
  const p = dadosOuNaoEncontrada(await lerVeiculo(codigoDoSlug(slugLimpo(slug))));
  const v = p.veiculo;
  // Prefixo antigo ou errado: 308 para o endereço atual (CA-483-03).
  if (!ehCaminhoCanonico(slug, v.caminho)) permanentRedirect(v.caminho);

  return (
    <CascaDaVitrine empresa={p.empresa} whatsapp={p.whatsapp}>
      <section className="bloco">
        <div className="pv">
          <Galeria fotos={v.fotos} tipo={v.tipo} titulo={v.titulo} />
          <div className="pv__lado">
            <div className="mig">
              <Link prefetch={false} href="/vitrine#lista">Veículos à venda</Link> › <span>{v.titulo}</span>
            </div>
            <h1>{v.titulo}</h1>
            <div className="preco">{v.preco}</div>
            <div className="fichas">
              <div>
                <small>Ano</small>
                {v.anos}
              </div>
              {v.km && (
                <div>
                  <small>Km</small>
                  {v.km}
                </div>
              )}
              <div>
                <small>Cor</small>
                {v.cor}
              </div>
              {v.combustivel && (
                <div>
                  <small>Combustível</small>
                  {v.combustivel}
                </div>
              )}
              <div>
                <PlacaFinal texto={v.placa_final} />
              </div>
              {v.revisoes && (
                <div>
                  <small>Revisões</small>
                  {v.revisoes}
                </div>
              )}
            </div>
            <div className="acoes">
              <a className="btn btn--solido" href="#formulario">
                {v.rotulo_quero}
              </a>
              <BotaoWhatsapp whatsapp={v.whatsapp} variante="suave" />
            </div>
          </div>
        </div>
      </section>
      <BlocoDeContato contato={p.contato} formulario={p.formulario} />
    </CascaDaVitrine>
  );
}
