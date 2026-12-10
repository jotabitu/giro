import type { Metadata } from "next";
import { MeuPerfilDoPainel } from "@/components/perfil/MeuPerfil";

export const metadata: Metadata = { title: "Meu perfil" };

export default function Pagina() {
  return <MeuPerfilDoPainel />;
}
