import type { Metadata } from "next";
import { Suspense } from "react";
import { ListaCobranca } from "@/components/plataforma/ListaCobranca";

export const metadata: Metadata = { title: "Cobrança das assinaturas" };

export default function Pagina() {
  return (
    <Suspense>
      <ListaCobranca />
    </Suspense>
  );
}
