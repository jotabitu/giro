import type { NextConfig } from "next";

// Frontend e API na mesma origem (ADR 0013): o navegador chama /api/ no host do próprio
// frontend e o Next repassa ao Django. O Host original segue em X-Forwarded-Host, que o Django
// usa para achar a empresa (USE_X_FORWARDED_HOST). Só para desenvolvimento: em homologação e
// produção o proxy reverso manda /api/ direto ao Django, sem passar pelo Next (ADR 0018).
// O destino é lido no build (output standalone): defina API_URL_INTERNA ao construir a imagem.
const apiInterna = process.env.API_URL_INTERNA ?? "http://backend:8000";

const config: NextConfig = {
  reactStrictMode: true,
  output: "standalone",
  // A API do Django termina em barra; sem isto o Next redireciona /api/x/ para /api/x em laço.
  skipTrailingSlashRedirect: true,
  // O corpo repassado a /api/ é cortado em 10 MB por padrão e derruba a conexão (500, ECONNRESET). 12 MB é o limite do proxy de
  // homologação e produção (infra/proxy), que responde 413 acima; a foto de até 10 MB passa e a API decide o resto (T-450).
  experimental: { middlewareClientMaxBodySize: "12mb" },
  // Cabeçalhos fixos de segurança (S-18). A CSP, que depende de nonce, sai de src/middleware.ts.
  // HSTS só vale sobre HTTPS; o Django cobre /api/ e o proxy reverso pode repeti-lo.
  async headers() {
    return [
      // Página pública do recibo (T-436, S-15): nunca em cache de navegador ou proxy e fora dos buscadores.
      {
        source: "/recibo",
        headers: [
          { key: "Cache-Control", value: "no-store" },
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
        ],
      },
      // Página pública da proposta (T-503, VEN-15, S-15): como o recibo, nunca em cache e fora dos buscadores.
      {
        source: "/proposta",
        headers: [
          { key: "Cache-Control", value: "no-store" },
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
        ],
      },
      // Site público da vitrine (T-483, ADR 0045, item 6): nada guarda cópia da página, em lugar nenhum. "No site", preço e
      // plano valem no próximo acesso. `/vitrine/:path*` cobre também `/vitrine`.
      { source: "/vitrine/:path*", headers: [{ key: "Cache-Control", value: "no-store" }] },
      // A seleção é link enviado a uma pessoa: fora dos buscadores, também no cabeçalho (segurança, ponto 8).
      { source: "/vitrine/selecao/:path*", headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }] },
      {
        source: "/:path*",
        headers: [
          { key: "Referrer-Policy", value: "same-origin" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          {
            key: "Strict-Transport-Security",
            value: "max-age=31536000; includeSubDomains; preload",
          },
        ],
      },
    ];
  },
  async rewrites() {
    // A versão com barra vem primeiro: o padrão :path* perde a barra final e o Django redirecionaria.
    return [
      { source: "/api/:path*/", destination: `${apiInterna}/api/:path*/` },
      { source: "/api/:path*", destination: `${apiInterna}/api/:path*` },
    ];
  },
};

export default config;
