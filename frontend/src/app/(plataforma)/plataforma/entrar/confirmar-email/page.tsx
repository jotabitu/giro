import type { Metadata } from "next";
import { ConfirmarEmail } from "@/components/perfil/ConfirmarEmail";

export const metadata: Metadata = { title: "Confirmar e-mail", referrer: "no-referrer" };

export default function Pagina() {
  return <ConfirmarEmail painel />;
}
