import type { Metadata } from "next";
import { BlocoDeContato, DestaqueDoTopo } from "@/components/vitrine/Blocos";
import { CascaDaVitrine } from "@/components/vitrine/CascaDaVitrine";
import { ListaDosVeiculos } from "@/components/vitrine/ListaDosVeiculos";
import { dadosOuNaoEncontrada, lerVitrine } from "@/lib/vitrine/servidor";
import { METADADOS_NAO_ENCONTRADA, metadadosDaPagina } from "@/lib/vitrine/metadados";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const l = await lerVitrine();
  return l.tipo === "ok" ? metadadosDaPagina(l.dados.metadados) : METADADOS_NAO_ENCONTRADA;
}

export default async function PaginaDaVitrine({ searchParams }: { searchParams: Promise<{ veiculo?: string | string[] }> }) {
  const p = dadosOuNaoEncontrada(await lerVitrine());
  const { veiculo } = await searchParams;
  const pedido = typeof veiculo === "string" ? veiculo : null;
  // "Quero esta moto" leva a ?veiculo=<código>: o formulário só o escolhe se ele está entre as opções.
  const escolhido = pedido && p.formulario.veiculos.some((o) => o.codigo === pedido) ? pedido : p.formulario.escolhido;
  return (
    <CascaDaVitrine empresa={p.empresa} whatsapp={p.whatsapp}>
      <DestaqueDoTopo destaque={p.destaque} />
      <ListaDosVeiculos lista={p.lista} />
      <BlocoDeContato contato={p.contato} formulario={{ ...p.formulario, escolhido }} />
    </CascaDaVitrine>
  );
}
