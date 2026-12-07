import type { Metadata } from "next";
import { Suspense } from "react";
import { AuditoriaDaPlataforma } from "@/components/plataforma/AuditoriaDaPlataforma";

export const metadata: Metadata = { title: "Auditoria de acessos" };

export default function Pagina() {
  return (
    <Suspense>
      <AuditoriaDaPlataforma />
    </Suspense>
  );
}
