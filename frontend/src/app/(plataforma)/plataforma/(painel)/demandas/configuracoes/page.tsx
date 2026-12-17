import type { Metadata } from "next";
import { ConfiguracaoDasDemandas } from "@/components/plataforma/demandas/ConfiguracaoDasDemandas";

export const metadata: Metadata = { title: "Configurar as demandas" };

export default function Pagina() {
  return <ConfiguracaoDasDemandas />;
}
