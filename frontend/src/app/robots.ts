import type { MetadataRoute } from "next";
import { headers } from "next/headers";
import { ehHostDaPlataforma } from "@/lib/host-plataforma";
import { origemDoHost, subdominioDaEmpresa } from "@/lib/vitrine/host";

export const dynamic = "force-dynamic";

/**
 * robots.txt. No host admin (ADR 0046, item 1), nada abre aos buscadores. No host de uma empresa (ADR 0045, item 7), só /vitrine abre
 * e o sitemap é dela; o resultado é o mesmo com a vitrine aberta ou fechada. No host da landing, tudo liberado (o comportamento de sempre).
 */
export default async function robots(): Promise<MetadataRoute.Robots> {
  const h = await headers();
  const host = h.get("host");
  if (ehHostDaPlataforma(host)) return { rules: { userAgent: "*", disallow: "/" } };
  if (!host || !subdominioDaEmpresa(host)) return { rules: { userAgent: "*", allow: "/" } };
  return {
    rules: { userAgent: "*", allow: "/vitrine", disallow: "/" },
    sitemap: `${origemDoHost(host, h.get("x-forwarded-proto"))}/vitrine/sitemap.xml`,
  };
}
