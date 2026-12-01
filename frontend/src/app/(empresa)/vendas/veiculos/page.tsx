import type { Metadata } from "next";
import { VeiculosAVenda } from "@/components/vendas/mostruario/VeiculosAVenda";

export const metadata: Metadata = { title: "Veículos à venda" };

export default function VeiculosAVendaPagina() {
  return <VeiculosAVenda />;
}
