import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { CobrarFatura } from "@/components/plataforma/CobrarFatura";
import { ListaCobranca } from "@/components/plataforma/ListaCobranca";

export const metadata: Metadata = { title: "Cobrar fatura" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return (
    <Suspense>
      <ListaCobranca sobre={<CobrarFatura id={id} />} />
    </Suspense>
  );
}
