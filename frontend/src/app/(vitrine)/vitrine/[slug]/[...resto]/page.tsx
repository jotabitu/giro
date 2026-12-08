import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { METADADOS_NAO_ENCONTRADA } from "@/lib/vitrine/metadados";

export const dynamic = "force-dynamic";

export const metadata: Metadata = METADADOS_NAO_ENCONTRADA;

/**
 * Caminho mais fundo que as páginas do site (/vitrine/a/b, /vitrine/selecao/a/b): sem esta rota cairia no 404 padrão do
 * Next, fora da "não encontrada" única da VEN-24.
 */
export default function CaminhoSemPagina(): never {
  notFound();
}
