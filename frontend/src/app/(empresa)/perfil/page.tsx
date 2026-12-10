import type { Metadata } from "next";
import { MeuPerfil } from "@/components/perfil/MeuPerfil";

export const metadata: Metadata = { title: "Meu perfil" };

export default function Pagina() {
  return <MeuPerfil />;
}
