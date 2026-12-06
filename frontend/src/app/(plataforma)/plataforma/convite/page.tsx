import type { Metadata } from "next";
import { AceitarConvitePlataforma } from "@/components/plataforma/AceitarConvitePlataforma";

export const metadata: Metadata = { title: "Convite da equipe" };

export default function Pagina() {
  return <AceitarConvitePlataforma />;
}
