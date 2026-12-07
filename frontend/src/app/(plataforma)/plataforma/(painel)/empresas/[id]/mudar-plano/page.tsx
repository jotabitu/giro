import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { MudarPlano } from "@/components/plataforma/MudarPlano";

export const metadata: Metadata = { title: "Mudar plano" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return <MudarPlano id={id} />;
}
