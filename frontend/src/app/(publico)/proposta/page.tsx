import type { Metadata } from "next";
import { PropostaDaVenda } from "@/components/proposta/PropostaDaVenda";

export const metadata: Metadata = { title: "Proposta de compra", referrer: "no-referrer", robots: { index: false, follow: false } };

export default function Pagina() {
  return <PropostaDaVenda />;
}
