import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { EstenderTeste } from "@/components/plataforma/EstenderTeste";

export const metadata: Metadata = { title: "Estender teste" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return <EstenderTeste id={id} />;
}
