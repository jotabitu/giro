import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { DetalheDaDemanda } from "@/components/plataforma/demandas/DetalheDaDemanda";

export const metadata: Metadata = { title: "Demanda" };

export default async function Pagina({ params, searchParams }: { params: Promise<{ codigo: string }>; searchParams: Promise<{ imagens_falharam?: string }> }) {
  const codigo = (await params).codigo.toUpperCase();
  if (!/^DEM-\d+$/.test(codigo)) notFound();
  // Vem da Nova demanda quando alguma imagem não foi enviada depois de criar.
  const falharam = Number((await searchParams).imagens_falharam ?? 0);
  return <DetalheDaDemanda codigo={codigo} imagensQueFalharam={Number.isInteger(falharam) && falharam > 0 && falharam <= 20 ? falharam : 0} />;
}
