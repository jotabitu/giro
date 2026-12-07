import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { EntrarComoSuporte } from "@/components/plataforma/EntrarComoSuporte";

export const metadata: Metadata = { title: "Entrar como suporte" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return <EntrarComoSuporte id={id} />;
}
