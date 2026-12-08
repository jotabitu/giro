import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { DetalheDaFatura } from "@/components/plataforma/DetalheDaFatura";
import { ListaCobranca } from "@/components/plataforma/ListaCobranca";

export const metadata: Metadata = { title: "Fatura" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return (
    <Suspense>
      <ListaCobranca sobre={<DetalheDaFatura id={id} />} />
    </Suspense>
  );
}
