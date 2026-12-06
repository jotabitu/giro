import type { Metadata } from "next";
import { RegrasDeNegocio } from "@/components/admin/RegrasDeNegocio";

export const metadata: Metadata = { title: "Regras de negócio" };

export default function PaginaRegrasDeNegocio() {
  return <RegrasDeNegocio />;
}
