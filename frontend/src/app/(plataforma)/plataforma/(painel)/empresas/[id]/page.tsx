import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { DetalheEmpresa } from "@/components/plataforma/DetalheEmpresa";

export const metadata: Metadata = { title: "Empresa" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return <DetalheEmpresa id={id} />;
}
