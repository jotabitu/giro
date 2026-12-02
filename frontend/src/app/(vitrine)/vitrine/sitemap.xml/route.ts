import { origemDoHost } from "@/lib/vitrine/host";
import { lerVitrine, pedidoAtual, protocoloAtual } from "@/lib/vitrine/servidor";

export const dynamic = "force-dynamic";

function escapar(texto: string): string {
  return texto.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&apos;");
}

const SEM_CACHE = { "Cache-Control": "no-store" };

/** Sitemap simples (ADR 0045, item 7): /vitrine e o caminho de cada veículo no site, sem lastmod. Fechada, o mesmo 404 das páginas. */
export async function GET() {
  const pedido = await pedidoAtual();
  const l = pedido ? await lerVitrine() : null;
  if (!pedido || !l || l.tipo !== "ok") {
    return new Response("Não encontrada.", { status: 404, headers: { ...SEM_CACHE, "Content-Type": "text/plain; charset=utf-8", "X-Robots-Tag": "noindex" } });
  }
  const origem = origemDoHost(pedido.host, await protocoloAtual());
  const caminhos = ["/vitrine", ...l.dados.lista.veiculos.map((v) => v.caminho)];
  const corpo = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${caminhos
    .map((c) => `  <url><loc>${escapar(origem + c)}</loc></url>`)
    .join("\n")}\n</urlset>\n`;
  return new Response(corpo, { headers: { ...SEM_CACHE, "Content-Type": "application/xml; charset=utf-8" } });
}
