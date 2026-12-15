import type { Metadata } from "next";
import { PaginaDeImportacao } from "@/components/importacao/PaginaDeImportacao";

export const metadata: Metadata = { title: "Importar clientes" };

export default function ImportarClientes() {
  return <PaginaDeImportacao tipo="clientes" />;
}
