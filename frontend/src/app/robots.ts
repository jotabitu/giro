import type { MetadataRoute } from "next";
import { headers } from "next/headers";
import { origemDoHost, subdominioDaEmpresa } from "@/lib/vitrine/host";

export const dynamic = "force-dynamic";

/**
 * robots.txt (ADR 0045, item 7). No host de uma empresa, só /vitrine abre aos buscadores e o sitemap é dela; o resultado é o mesmo
 * com a vitrine aberta ou fechada. No host da landing e no da plataforma, tudo liberado (o comportamento de sempre, sem arquivo).
 */
export default async function robots(): Promise<MetadataRoute.Robots> {
  const h = await headers();
  const host = h.get("host");
  if (!host || !subdominioDaEmpresa(host)) return { rules: { userAgent: "*", allow: "/" } };
  return {
    rules: { userAgent: "*", allow: "/vitrine", disallow: "/" },
    sitemap: `${origemDoHost(host, h.get("x-forwarded-proto"))}/vitrine/sitemap.xml`,
  };
}
