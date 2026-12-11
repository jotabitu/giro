import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { EditarPlano } from "@/components/plataforma/EditarPlano";

export const metadata: Metadata = { title: "Editar plano" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return <EditarPlano id={id} />;
}
