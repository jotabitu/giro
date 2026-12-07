import type { Metadata } from "next";
import { Suspense } from "react";
import { DetalheDaFatura } from "@/components/plataforma/DetalheDaFatura";
import { ListaCobranca } from "@/components/plataforma/ListaCobranca";

export const metadata: Metadata = { title: "Fatura" };

export default async function Pagina({ params }: { params: Promise<{ codigo: string }> }) {
  const { codigo } = await params;
  return (
    <Suspense>
      <ListaCobranca sobre={<DetalheDaFatura codigo={decodeURIComponent(codigo)} />} />
    </Suspense>
  );
}
