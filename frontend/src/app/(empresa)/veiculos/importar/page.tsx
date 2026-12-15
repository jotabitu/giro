import type { Metadata } from "next";
import { PaginaDeImportacao } from "@/components/importacao/PaginaDeImportacao";

export const metadata: Metadata = { title: "Importar veículos" };

export default function ImportarVeiculos() {
  return <PaginaDeImportacao tipo="veiculos" />;
}
