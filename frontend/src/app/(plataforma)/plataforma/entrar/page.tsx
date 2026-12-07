import type { Metadata } from "next";
import { Suspense } from "react";
import { EntrarNoPainel } from "@/components/plataforma/EntrarNoPainel";

export const metadata: Metadata = { title: "Entrar no painel" };

export default function Pagina() {
  return (
    <Suspense>
      <EntrarNoPainel />
    </Suspense>
  );
}
