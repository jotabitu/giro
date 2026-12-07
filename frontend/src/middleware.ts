import { NextResponse, type NextRequest } from "next/server";
import { montarCsp, novoNonce } from "@/lib/csp";
import { mostraLanding } from "@/lib/host-landing";
import { ehCaminhoDaPlataforma, ehHostDaPlataforma, rotaDoPainel } from "@/lib/host-plataforma";

const DEV = process.env.NODE_ENV !== "production";

/** Último segmento com extensão de arquivo (`/robots.txt`, `/icon.ico`, `/marca/x.svg`): não é tela do painel e não se reescreve. */
const temExtensao = (caminho: string): boolean => /\.[^/]+$/.test(caminho);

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
  const irPara = (destino: string, status = 307) => {
    const protocolo = req.headers.get("x-forwarded-proto") ?? req.nextUrl.protocol.replace(":", "");
    return NextResponse.redirect(new URL(destino, `${protocolo}://${host ?? req.nextUrl.host}`), status);
  };

  // Caminho que nenhuma página tem: o Next responde 404 com a página "não encontrada".
  const naoEncontrada = () => {
    const csp = montarCsp(novoNonce(), DEV, process.env.GIRO_ARQUIVOS_ORIGEM);
    headers.set("content-security-policy", csp);
    const inexistente = req.nextUrl.clone();
    inexistente.pathname = "/_plataforma-so-no-host-admin";
    inexistente.search = "";
    const resposta = NextResponse.rewrite(inexistente, { request: { headers } });
    resposta.headers.set("content-security-policy", csp);
    return resposta;
  };

  const hostAdmin = ehHostDaPlataforma(host);
  const prefetch = req.headers.has("next-router-prefetch") || req.headers.get("purpose") === "prefetch";

  // Painel da plataforma por host (ADR 0046 e adendo de 07 dez 2026). No host admin as telas do painel não levam o prefixo:
  // a barra mostra /empresas e o Next serve (plataforma)/plataforma/empresas. As pastas continuam sob /plataforma porque
  // /entrar e /convite também existem na locadora e o App Router não aceita duas pastas para a mesma URL.
  if (hostAdmin) {
    // Link antigo (favorito, convite já enviado): 308 para a rota sem prefixo, com a mesma consulta.
    // O fragmento (#token) não vai ao servidor; o navegador o mantém quando o Location não traz um.
    if (ehCaminhoDaPlataforma(caminho)) {
      const sem = rotaDoPainel(caminho);
      // Destino que o navegador leria como outro host ("//evil.com") ou com contrabarra: 404, sem confiar só na limpeza do Next.
      if (sem.startsWith("//") || /\\|%5c/i.test(sem)) return naoEncontrada();
      return irPara(`${sem}${req.nextUrl.search}`, 308);
    }
    if (!caminho.startsWith("/_next/") && !temExtensao(caminho)) {
      const csp = montarCsp(novoNonce(), DEV, process.env.GIRO_ARQUIVOS_ORIGEM);
      headers.set("content-security-policy", csp);
      const interno = req.nextUrl.clone();
      interno.pathname = caminho === "/" ? "/plataforma" : `/plataforma${caminho}`;
      const reescrita = NextResponse.rewrite(interno, { request: { headers } });
      reescrita.headers.set("content-security-policy", csp);
      return reescrita;
    }
  }

  // /plataforma/... fora do host admin é 404 sempre, antes de qualquer atalho: o cabeçalho de prefetch é do cliente e não pode contorná-lo.
  if (ehCaminhoDaPlataforma(caminho) && !hostAdmin) return naoEncontrada();

  // Prefetch fora do host admin não precisa de CSP nem de decisão por host: segue como antes de o matcher incluí-lo.
  if (prefetch && !hostAdmin) return NextResponse.next();

  // "/" (T-489): landing pública só no domínio da plataforma; no subdomínio da empresa, /entrar.
  if (caminho === "/" && !hostAdmin && !mostraLanding(host)) return irPara("/entrar");

  // Páginas: CSP com nonce na requisição (o Next lê daqui para marcar os próprios scripts)
  // e na resposta (o navegador aplica).
  const csp = montarCsp(novoNonce(), DEV, process.env.GIRO_ARQUIVOS_ORIGEM);
  headers.set("content-security-policy", csp);

  const resposta = NextResponse.next({ request: { headers } });
  resposta.headers.set("content-security-policy", csp);
  return resposta;
}

export const config = {
  // Tudo, menos os estáticos do Next. O prefetch entra: no host admin a reescrita vale para ele também (ADR 0046, adendo, item 1).
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
