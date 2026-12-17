import type { Metadata } from "next";
import { Suspense } from "react";
import { NovaDemanda } from "@/components/plataforma/demandas/NovaDemanda";

export const metadata: Metadata = { title: "Nova demanda" };

export default function Pagina() {
  return (
    <Suspense>
      <NovaDemanda />
    </Suspense>
  );
}
