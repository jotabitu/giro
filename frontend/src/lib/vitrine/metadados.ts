// Metadados de cada página pública: os textos vêm prontos da API (`metadados`); o Next escapa no <title> e nas <meta>
// (CA-483-07). A seleção sai com `indexar: false` (VEN-24, "Buscadores").
import type { Metadata } from "next";
import type { MetadadosDaVitrine } from "./tipos";

export function metadadosDaPagina(m: MetadadosDaVitrine): Metadata {
  return {
    title: { absolute: m.titulo },
    description: m.descricao,
    robots: m.indexar ? { index: true, follow: true } : { index: false, follow: false },
    alternates: m.canonico ? { canonical: m.canonico } : undefined,
    referrer: "strict-origin-when-cross-origin",
    openGraph: {
      type: "website",
      title: m.og_titulo,
      description: m.og_descricao,
      ...(m.og_imagem ? { images: [{ url: m.og_imagem }] } : {}),
    },
    twitter: { card: m.og_imagem ? "summary_large_image" : "summary", title: m.og_titulo, description: m.og_descricao },
  };
}

export const METADADOS_NAO_ENCONTRADA: Metadata = {
  title: { absolute: "Página não encontrada" },
  robots: { index: false, follow: false },
};
