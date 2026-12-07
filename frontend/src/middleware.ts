import { NextResponse, type NextRequest } from "next/server";
import { montarCsp, novoNonce } from "@/lib/csp";
import { mostraLanding } from "@/lib/host-landing";
import { ehCaminhoDaPlataforma, ehHostDaPlataforma } from "@/lib/host-plataforma";

const DEV = process.env.NODE_ENV !== "production";

export function middleware(req: NextRequest) {
  const headers = new Headers(req.headers);

  // /api/ (só em dev: em homologação e produção o proxy reverso manda /api/ direto ao Django).
  // Proxy de mesma origem (ADR 0013, 0018 item 4): o X-Forwarded-For que o cliente mandou não
  // pode chegar ao Django, que conta os proxies confiáveis da direita para achar o IP do ator.
  if (req.nextUrl.pathname.startsWith("/api/")) {
    headers.delete("x-forwarded-for");
    return NextResponse.next({ request: { headers } });
  }

  const host = req.headers.get("host");
  const caminho = req.nextUrl.pathname;
  // Mesmo host que o navegador pediu (req.url pode trazer o endereço interno do Next). O proxy
  // sobrescreve Host e X-Forwarded-Proto (infra/proxy/snippets/giro-locais.conf.template).
  const irPara = (destino: string) => {
    const protocolo = req.headers.get("x-forwarded-proto") ?? req.nextUrl.protocol.replace(":", "");
    return NextResponse.redirect(new URL(destino, `${protocolo}://${host ?? req.nextUrl.host}`));
  };

  // Painel da plataforma por host (ADR 0046, item 3). No host admin, "/" vai para o painel e "/entrar" para o login do painel:
  // o /entrar da locadora chamaria uma API que o schema public não tem. Em qualquer outro host, /plataforma/... não existe.
  const hostAdmin = ehHostDaPlataforma(host);
  if (hostAdmin && caminho === "/") return irPara("/plataforma");
  if (hostAdmin && caminho === "/entrar") return irPara("/plataforma/entrar");

  // "/" (T-489): landing pública só no domínio da plataforma; no subdomínio da empresa, /entrar.
  if (caminho === "/" && !hostAdmin && !mostraLanding(host)) return irPara("/entrar");

  // Páginas: CSP com nonce na requisição (o Next lê daqui para marcar os próprios scripts)
  // e na resposta (o navegador aplica).
  const csp = montarCsp(novoNonce(), DEV, process.env.GIRO_ARQUIVOS_ORIGEM);
  headers.set("content-security-policy", csp);

  if (ehCaminhoDaPlataforma(caminho) && !hostAdmin) {
    // Caminho que nenhuma página tem: o Next responde 404 com a página "não encontrada".
    const inexistente = req.nextUrl.clone();
    inexistente.pathname = "/_plataforma-so-no-host-admin";
    inexistente.search = "";
    const naoEncontrada = NextResponse.rewrite(inexistente, { request: { headers } });
    naoEncontrada.headers.set("content-security-policy", csp);
    return naoEncontrada;
  }

  const resposta = NextResponse.next({ request: { headers } });
  resposta.headers.set("content-security-policy", csp);
  return resposta;
}

export const config = {
  // Tudo, menos os estáticos do Next e prefetch.
  matcher: [
    {
      source: "/((?!_next/static|_next/image|favicon.ico).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
