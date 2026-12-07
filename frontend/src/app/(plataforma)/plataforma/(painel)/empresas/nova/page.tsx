import type { Metadata } from "next";
import { CriarEmpresa } from "@/components/plataforma/CriarEmpresa";

export const metadata: Metadata = { title: "Criar empresa" };

export default function Pagina() {
  return <CriarEmpresa />;
}
