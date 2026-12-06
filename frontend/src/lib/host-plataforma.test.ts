import { describe, expect, it } from "vitest";
import { ehCaminhoDaPlataforma, ehHostDaPlataforma, hostDaPlataforma, loginComProximo, proximoSeguro } from "./host-plataforma";

describe("host do painel (ADR 0046, item 3)", () => {
  it("monta o host pelo subdomínio e pelo domínio base", () => {
    expect(hostDaPlataforma("admin", "giro.ceo")).toBe("admin.giro.ceo");
    expect(hostDaPlataforma(undefined, undefined)).toBe("admin.localhost");
    expect(hostDaPlataforma(" Painel ", "Giro.ceo:443")).toBe("painel.giro.ceo");
  });

  it("reconhece só o host admin, com ou sem porta", () => {
    expect(ehHostDaPlataforma("admin.localhost:3000", "admin", "localhost")).toBe(true);
    expect(ehHostDaPlataforma("ADMIN.giro.ceo", "admin", "giro.ceo")).toBe(true);
    expect(ehHostDaPlataforma("motorapida.giro.ceo", "admin", "giro.ceo")).toBe(false);
    expect(ehHostDaPlataforma("giro.ceo", "admin", "giro.ceo")).toBe(false);
    expect(ehHostDaPlataforma("localhost:3000", "admin", "localhost")).toBe(false);
    expect(ehHostDaPlataforma(null, "admin", "localhost")).toBe(false);
  });

  it("reconhece o caminho do painel", () => {
    expect(ehCaminhoDaPlataforma("/plataforma")).toBe(true);
    expect(ehCaminhoDaPlataforma("/plataforma/empresas")).toBe(true);
    expect(ehCaminhoDaPlataforma("/plataformas")).toBe(false);
    expect(ehCaminhoDaPlataforma("/entrar")).toBe(false);
  });
});

describe("?proximo= do login (B2)", () => {
  it("aceita caminho do painel, com consulta", () => {
    expect(proximoSeguro("/plataforma/empresas")).toBe("/plataforma/empresas");
    expect(proximoSeguro("/plataforma/empresas?codigo=fatura_atrasada")).toBe("/plataforma/empresas?codigo=fatura_atrasada");
    expect(proximoSeguro("/plataforma/empresas?busca=moto%20rapida")).toBe("/plataforma/empresas?busca=moto%20rapida");
  });

  it.each([
    ["vazio", ""],
    ["fora do painel", "/inicio"],
    ["a própria raiz do painel", "/plataforma"],
    ["parecido com o painel", "/plataforma-falsa/x"],
    ["outro site", "https://evil.example/plataforma/x"],
    ["sem barra", "plataforma/x"],
    ["duas barras", "/plataforma//evil.example"],
    ["dois pontos", "/plataforma/../inicio"],
    ["dois pontos codificados", "/plataforma/%2e%2e/inicio"],
    ["dois pontos codificados duas vezes", "/plataforma/%252e%252e/inicio"],
    ["barra invertida", "/plataforma/\\evil.example"],
    ["barra invertida codificada", "/plataforma/%5Cevil.example"],
    ["duas barras codificadas", "/plataforma/%2F%2Fevil.example"],
    ["esquema", "/plataforma/javascript:alert(1)"],
    ["esquema codificado", "/plataforma/javascript%3Aalert(1)"],
    ["quebra de linha", "/plataforma/x\r\nLocation: https://evil.example"],
    ["codificação quebrada", "/plataforma/%E0%A4%A"],
  ])("ignora %s", (_nome, valor) => {
    expect(proximoSeguro(valor)).toBeNull();
  });

  it("ignora nulo e indefinido", () => {
    expect(proximoSeguro(null)).toBeNull();
    expect(proximoSeguro(undefined)).toBeNull();
  });

  it("monta o login com o caminho de volta", () => {
    expect(loginComProximo("/plataforma/empresas?codigo=x")).toBe("/plataforma/entrar?proximo=%2Fplataforma%2Fempresas%3Fcodigo%3Dx");
    expect(loginComProximo("/plataforma")).toBe("/plataforma/entrar");
    expect(loginComProximo("/outro")).toBe("/plataforma/entrar");
  });
});
