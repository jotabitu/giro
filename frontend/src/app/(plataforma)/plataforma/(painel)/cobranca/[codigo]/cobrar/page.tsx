import type { Metadata } from "next";
import { Suspense } from "react";
import { CobrarFatura } from "@/components/plataforma/CobrarFatura";
import { ListaCobranca } from "@/components/plataforma/ListaCobranca";

export const metadata: Metadata = { title: "Cobrar fatura" };

export default async function Pagina({ params }: { params: Promise<{ codigo: string }> }) {
  const { codigo } = await params;
  return (
    <Suspense>
      <ListaCobranca sobre={<CobrarFatura codigo={decodeURIComponent(codigo)} />} />
    </Suspense>
  );
}
