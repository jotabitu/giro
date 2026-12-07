import type { Metadata } from "next";
import { Suspense } from "react";
import { CobrarAtrasadas } from "@/components/plataforma/CobrarAtrasadas";
import { ListaCobranca } from "@/components/plataforma/ListaCobranca";

export const metadata: Metadata = { title: "Cobrar faturas atrasadas" };

export default function Pagina() {
  return (
    <Suspense>
      <ListaCobranca sobre={<CobrarAtrasadas />} />
    </Suspense>
  );
}
