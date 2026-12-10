import type { Metadata } from "next";
import { ListaDePlanos } from "@/components/plataforma/ListaDePlanos";

export const metadata: Metadata = { title: "Planos e preços" };

export default function Pagina() {
  return <ListaDePlanos />;
}
