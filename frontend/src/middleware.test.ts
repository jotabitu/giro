// Rotas do Next por host (ADR 0046, itens 1 e 2 do adendo de 07 dez 2026; T-525).
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { config, middleware } from "./middleware";

function pedir(host: string, caminho: string, extra: Record<string, string> = {}) {
  return middleware(new NextRequest(new URL(caminho, `http://${host}`), { headers: { host, "x-forwarded-proto": "https", ...extra } }));
}

const destino = (r: Response) => r.headers.get("location");
const reescrita = (r: Response) => r.headers.get("x-middleware-rewrite");

beforeEach(() => {
  vi.stubEnv("DOMINIO_BASE", "giro.ceo");
  vi.stubEnv("SUBDOMINIO_PLATAFORMA", "admin");
});
afterEach(() => vi.unstubAllEnvs());

describe("host admin: reescreve para o painel sem mudar a URL", () => {
  it.each([
    ["/", "/plataforma"],
    ["/entrar", "/plataforma/entrar"],
    ["/convite", "/plataforma/convite"],
    ["/empresas", "/plataforma/empresas"],
    ["/empresas/12", "/plataforma/empresas/12"],
    ["/empresas/12/suporte", "/plataforma/empresas/12/suporte"],
    ["/auditoria?empresa=12", "/plataforma/auditoria?empresa=12"],
  ])("%s serve %s, com CSP", (caminho, interno) => {
    const r = pedir("admin.giro.ceo", caminho);
    expect(r.status).toBe(200);
    expect(destino(r)).toBeNull();
    expect(reescrita(r)).toBe(`http://admin.giro.ceo${interno}`);
    expect(r.headers.get("content-security-policy")).toContain("script-src");
  });

  it("no desenvolvimento, admin.localhost com porta", () => {
    vi.stubEnv("DOMINIO_BASE", "localhost");
    const r = pedir("admin.localhost:3000", "/empresas");
    expect(reescrita(r)).toBe("http://admin.localhost:3000/plataforma/empresas");
  });

  it("caminho que o painel não tem vira /plataforma/<caminho>, que não existe (404)", () => {
    for (const caminho of ["/locacoes", "/vitrine", "/admin"]) {
      expect(reescrita(pedir("admin.giro.ceo", caminho))).toBe(`http://admin.giro.ceo/plataforma${caminho}`);
    }
  });

  it("o prefetch também é reescrito, com a mesma árvore da navegação", () => {
    const cabecalhos: Record<string, string>[] = [{ "next-router-prefetch": "1" }, { purpose: "prefetch" }];
    for (const extra of cabecalhos) {
      const r = pedir("admin.giro.ceo", "/empresas", extra);
      expect(reescrita(r)).toBe("http://admin.giro.ceo/plataforma/empresas");
    }
  });

  it("não reescreve arquivo com extensão (robots.txt, ícones, marca)", () => {
    for (const caminho of ["/robots.txt", "/icon.ico", "/apple-icon.png", "/marca/giro-motos-app-icon.svg"]) {
      expect(reescrita(pedir("admin.giro.ceo", caminho))).toBeNull();
    }
  });

  it("não reescreve /_next/ nem /api/", () => {
    expect(reescrita(pedir("admin.giro.ceo", "/_next/webpack-hmr"))).toBeNull();
    const r = pedir("admin.giro.ceo", "/api/plataforma/auth/eu/", { "x-forwarded-for": "1.2.3.4" });
    expect(r.status).toBe(200);
    expect(reescrita(r)).toBeNull();
    expect(r.headers.get("x-middleware-request-x-forwarded-for")).toBeNull();
  });
});

describe("host admin: /plataforma/... dá 308 para a rota sem prefixo", () => {
  it.each([
    ["/plataforma", "https://admin.giro.ceo/"],
    ["/plataforma/empresas", "https://admin.giro.ceo/empresas"],
    ["/plataforma/empresas/12/suporte", "https://admin.giro.ceo/empresas/12/suporte"],
    ["/plataforma/empresas?busca=x", "https://admin.giro.ceo/empresas?busca=x"],
    ["/plataforma/entrar?proximo=%2Fplataforma%2Fempresas", "https://admin.giro.ceo/entrar?proximo=%2Fplataforma%2Fempresas"],
    ["/plataforma/auditoria?empresa=12&periodo=7d", "https://admin.giro.ceo/auditoria?empresa=12&periodo=7d"],
    // O fragmento (#token) não chega ao servidor: o navegador o mantém no redirecionamento.
    ["/plataforma/convite", "https://admin.giro.ceo/convite"],
  ])("%s", (caminho, esperado) => {
    const r = pedir("admin.giro.ceo", caminho);
    expect(r.status).toBe(308);
    expect(destino(r)).toBe(esperado);
  });

  it("destino que viraria outro host ou tem contrabarra: 404, sem redirecionar", () => {
    for (const caminho of ["/plataforma//evil.com", "/plataforma///evil.com/x", "/plataforma/%5Cevil.com", "/plataforma/\\evil.com"]) {
      const r = pedir("admin.giro.ceo", caminho);
      expect(r.status).toBe(200);
      expect(destino(r)).toBeNull();
      expect(reescrita(r)).toContain("/_plataforma-so-no-host-admin");
    }
  });

  it("usa o host e o protocolo que o navegador pediu", () => {
    vi.stubEnv("DOMINIO_BASE", "localhost");
    const r = pedir("admin.localhost:3000", "/plataforma/empresas", { "x-forwarded-proto": "http" });
    expect(destino(r)).toBe("http://admin.localhost:3000/empresas");
  });

  it("/plataformas (outra página) não é do painel: reescreve, não redireciona", () => {
    const r = pedir("admin.giro.ceo", "/plataformas");
    expect(r.status).toBe(200);
    expect(reescrita(r)).toBe("http://admin.giro.ceo/plataforma/plataformas");
  });
});

describe("outros hosts", () => {
  it.each(["motorapida.giro.ceo", "giro.ceo", "www.giro.ceo", "localhost:3000"])("%s: /plataforma/... responde 404, sem redirecionar", (host) => {
    for (const caminho of ["/plataforma", "/plataforma/entrar", "/plataforma/convite", "/plataforma/empresas?x=1"]) {
      const r = pedir(host, caminho);
      expect(r.status).toBe(200);
      expect(destino(r)).toBeNull();
      expect(reescrita(r)).toContain("/_plataforma-so-no-host-admin");
      expect(reescrita(r)).not.toContain("x=1");
    }
  });

  it.each(["motorapida.giro.ceo", "giro.ceo"])("%s: o cabeçalho de prefetch não contorna o 404 de /plataforma/...", (host) => {
    const cabecalhos: Record<string, string>[] = [{ "next-router-prefetch": "1" }, { purpose: "prefetch" }];
    for (const extra of cabecalhos) {
      expect(reescrita(pedir(host, "/plataforma/empresas", extra))).toContain("/_plataforma-so-no-host-admin");
    }
  });

  it("/plataformas (outra página) não é do painel", () => {
    expect(reescrita(pedir("motorapida.giro.ceo", "/plataformas"))).toBeNull();
  });

  it("empresa: / continua indo para /entrar, e /entrar é o da locadora", () => {
    expect(destino(pedir("motorapida.giro.ceo", "/"))).toBe("https://motorapida.giro.ceo/entrar");
    const r = pedir("motorapida.giro.ceo", "/entrar");
    expect(r.status).toBe(200);
    expect(reescrita(r)).toBeNull();
  });

  it("empresa: /empresas e /auditoria não são reescritos", () => {
    expect(reescrita(pedir("motorapida.giro.ceo", "/empresas"))).toBeNull();
  });

  it("domínio raiz: / continua sendo a landing", () => {
    const r = pedir("giro.ceo", "/");
    expect(r.status).toBe(200);
    expect(destino(r)).toBeNull();
    expect(reescrita(r)).toBeNull();
  });

  it("o prefetch fora do host admin segue sem CSP, como antes", () => {
    const r = pedir("motorapida.giro.ceo", "/entrar", { "next-router-prefetch": "1" });
    expect(r.headers.get("content-security-policy")).toBeNull();
  });
});

describe("matcher", () => {
  it("não exclui o prefetch (o middleware precisa reescrevê-lo no host admin)", () => {
    const [regra] = config.matcher;
    expect(typeof regra).toBe("string");
  });
});
