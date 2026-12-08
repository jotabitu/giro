import type { Metadata } from "next";
import { VisaoGeral } from "@/components/plataforma/VisaoGeral";

export const metadata: Metadata = { title: "Visão geral" };

export default function Pagina() {
  return <VisaoGeral />;
}
