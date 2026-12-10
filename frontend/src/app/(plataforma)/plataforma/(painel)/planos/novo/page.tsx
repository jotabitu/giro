import type { Metadata } from "next";
import { Suspense } from "react";
import { NovoPlano } from "@/components/plataforma/NovoPlano";

export const metadata: Metadata = { title: "Novo plano" };

export default function Pagina() {
  return (
    <Suspense>
      <NovoPlano />
    </Suspense>
  );
}
