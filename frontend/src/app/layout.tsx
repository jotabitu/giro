import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import type { Metadata, Viewport } from "next";
import { headers } from "next/headers";
import type { ReactNode } from "react";
import { AmbienteDaTela } from "@/components/casca/FaixaDataSimulada";
import { escopoDaRota } from "@/lib/host-plataforma";
import { cssDaMarca, ID_ESTILO_MARCA, MARCA_PADRAO } from "@/design-system/marca";
import { SCRIPT_DO_TEMA_INICIAL } from "@/design-system/tema";
import { cssDosTemas } from "@/design-system/tokens";
import { Provedores } from "@/lib/provedores";
import "./globals.css";

// Renderização por requisição: a CSP usa um nonce novo a cada resposta (src/middleware.ts), e
// página pré-renderizada em build não o recebe nos scripts inline do Next.
export const dynamic = "force-dynamic";

export const metadata: Metadata = { title: "Giro" };
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const cabecalhos = await headers();
  const escopo = escopoDaRota(cabecalhos.get("host"));
  // O script do tema sai antes da primeira pintura e leva o nonce da CSP desta requisição (src/middleware.ts).
  const nonce = /'nonce-([^']+)'/.exec(cabecalhos.get("content-security-policy") ?? "")?.[1];
  return (
    <html lang="pt-BR" data-theme="light" suppressHydrationWarning className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <head>
        {/* Tema da pessoa (USR-16), guardado no aparelho: evita piscar de claro para escuro. Texto fixo de tema.ts. */}
        {/* O navegador esconde o atributo nonce depois de aplicar a CSP; sem isto o React acusa diferença na hidratação. */}
        <script nonce={nonce} suppressHydrationWarning dangerouslySetInnerHTML={{ __html: SCRIPT_DO_TEMA_INICIAL }} />
        {/* CSS gerado só de tokens.ts e marca.ts (conteúdo próprio, cor validada como #rrggbb). */}
        <style dangerouslySetInnerHTML={{ __html: cssDosTemas() }} />
        {/* Marca da empresa: troca em execução por aplicarMarca(). As cores da empresa vêm de GET /api/marca/ (lib/marca-empresa.ts). */}
        <style id={ID_ESTILO_MARCA} dangerouslySetInnerHTML={{ __html: cssDaMarca(MARCA_PADRAO) }} />
      </head>
      <body>
        <AmbienteDaTela escopo={escopo} />
        <Provedores>{children}</Provedores>
      </body>
    </html>
  );
}
