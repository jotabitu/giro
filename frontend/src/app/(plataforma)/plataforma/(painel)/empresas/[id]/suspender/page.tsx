import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { SuspenderEmpresa } from "@/components/plataforma/SuspenderEmpresa";

export const metadata: Metadata = { title: "Suspender empresa" };

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  return <SuspenderEmpresa id={id} />;
}
