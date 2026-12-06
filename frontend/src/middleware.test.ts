// Rotas do Next por host (ADR 0046, item 3; T-525 L1-F1).
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { middleware } from "./middleware";

function pedir(host: string, caminho: string, extra: Record<string, string> = {}) {
  return middleware(new NextRequest(new URL(caminho, `http://${host}`), { headers: { host, "x-forwarded-proto": "https", ...extra } }));
}

const destino = (r: Response) => r.headers.get("location");

beforeEach(() => {
  vi.stubEnv("DOMINIO_BASE", "giro.ceo");
  vi.stubEnv("SUBDOMINIO_PLATAFORMA", "admin");
});
afterEach(() => vi.unstubAllEnvs());

describe("host admin", () => {
  it("/ vai para /plataforma", () => {
    const r = pedir("admin.giro.ceo", "/");
    expect(r.status).toBe(307);
    expect(destino(r)).toBe("https://admin.giro.ceo/plataforma");
  });

  it("/entrar vai para o login do painel, não para o da locadora", () => {
    expect(destino(pedir("admin.giro.ceo", "/entrar"))).toBe("https://admin.giro.ceo/plataforma/entrar");
  });

  it("no desenvolvimento, admin.localhost com porta", () => {
    vi.stubEnv("DOMINIO_BASE", "localhost");
    const r = pedir("admin.localhost:3000", "/", { "x-forwarded-proto": "http" });
    expect(destino(r)).toBe("http://admin.localhost:3000/plataforma");
  });

  it("serve /plataforma/... com CSP", () => {
    for (const caminho of ["/plataforma", "/plataforma/entrar", "/plataforma/convite", "/plataforma/empresas"]) {
      const r = pedir("admin.giro.ceo", caminho);
      expect(r.status).toBe(200);
      expect(r.headers.get("x-middleware-rewrite")).toBeNull();
      expect(r.headers.get("content-security-policy")).toContain("script-src");
    }
  });
});

describe("outros hosts", () => {
  it.each(["motorapida.giro.ceo", "giro.ceo", "www.giro.ceo", "localhost:3000"])("%s: /plataforma/... responde 404", (host) => {
    for (const caminho of ["/plataforma", "/plataforma/entrar", "/plataforma/convite", "/plataforma/empresas?x=1"]) {
      const r = pedir(host, caminho);
      expect(r.headers.get("x-middleware-rewrite")).toContain("/_plataforma-so-no-host-admin");
      expect(r.headers.get("x-middleware-rewrite")).not.toContain("x=1");
    }
  });

  it("/plataformas (outra página) não é do painel", () => {
    expect(pedir("motorapida.giro.ceo", "/plataformas").headers.get("x-middleware-rewrite")).toBeNull();
  });

  it("empresa: / continua indo para /entrar", () => {
    expect(destino(pedir("motorapida.giro.ceo", "/"))).toBe("https://motorapida.giro.ceo/entrar");
  });

  it("domínio raiz: / continua sendo a landing", () => {
    const r = pedir("giro.ceo", "/");
    expect(r.status).toBe(200);
    expect(destino(r)).toBeNull();
  });
});

describe("/api/", () => {
  it("segue direto, sem o X-Forwarded-For do cliente", () => {
    const r = pedir("admin.giro.ceo", "/api/plataforma/auth/eu/", { "x-forwarded-for": "1.2.3.4" });
    expect(r.status).toBe(200);
    expect(r.headers.get("x-middleware-request-x-forwarded-for")).toBeNull();
  });
});
