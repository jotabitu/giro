import type { Metadata } from "next";
import { Suspense } from "react";
import { Cancelamentos } from "@/components/plataforma/Cancelamentos";

export const metadata: Metadata = { title: "Cancelamentos" };

export default function Pagina() {
  return (
    <Suspense>
      <Cancelamentos />
    </Suspense>
  );
}
