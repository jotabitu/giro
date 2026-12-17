import type { Metadata } from "next";
import { Suspense } from "react";
import { QuadroDeDemandas } from "@/components/plataforma/demandas/QuadroDeDemandas";

export const metadata: Metadata = { title: "Demandas do Giro" };

export default function Pagina() {
  return (
    <Suspense>
      <QuadroDeDemandas />
    </Suspense>
  );
}
