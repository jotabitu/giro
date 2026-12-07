import type { Metadata } from "next";
import { Suspense } from "react";
import { ListaEmpresas } from "@/components/plataforma/ListaEmpresas";

export const metadata: Metadata = { title: "Empresas" };

export default function Pagina() {
  return (
    <Suspense>
      <ListaEmpresas />
    </Suspense>
  );
}
