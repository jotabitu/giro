import { describe, expect, it } from "vitest";
import { ehCaminhoDaPlataforma, ehHostDaPlataforma, hostDaPlataforma, loginComProximo, proximoSeguro, rotaDoPainel } from "./host-plataforma";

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

  it("reconhece o caminho interno do painel", () => {
    expect(ehCaminhoDaPlataforma("/plataforma")).toBe(true);
    expect(ehCaminhoDaPlataforma("/plataforma/empresas")).toBe(true);
    expect(ehCaminhoDaPlataforma("/plataformas")).toBe(false);
    expect(ehCaminhoDaPlataforma("/entrar")).toBe(false);
  });
});

describe("rotaDoPainel (adendo, item 3)", () => {
  it("tira o /plataforma da frente, se vier", () => {
    expect(rotaDoPainel("/plataforma")).toBe("/");
    expect(rotaDoPainel("/plataforma/empresas")).toBe("/empresas");
    expect(rotaDoPainel("/plataforma/empresas/12/suporte")).toBe("/empresas/12/suporte");
  });

  it("deixa como está o caminho que já vem sem prefixo", () => {
    expect(rotaDoPainel("/")).toBe("/");
    expect(rotaDoPainel("/empresas/12")).toBe("/empresas/12");
    expect(rotaDoPainel("/plataformas")).toBe("/plataformas");
  });
});

describe("?proximo= do login (adendo, item 4)", () => {
  it("aceita caminho do painel, com consulta", () => {
    expect(proximoSeguro("/empresas")).toBe("/empresas");
    expect(proximoSeguro("/empresas?codigo=fatura_atrasada")).toBe("/empresas?codigo=fatura_atrasada");
    expect(proximoSeguro("/empresas?busca=moto%20rapida")).toBe("/empresas?busca=moto%20rapida");
    expect(proximoSeguro("/auditoria?empresa=12")).toBe("/auditoria?empresa=12");
    expect(proximoSeguro("/")).toBe("/");
  });

  it("tira o /plataforma de link antigo", () => {
    expect(proximoSeguro("/plataforma/empresas")).toBe("/empresas");
    expect(proximoSeguro("/plataforma/empresas?busca=x")).toBe("/empresas?busca=x");
    expect(proximoSeguro("/plataforma")).toBe("/");
  });

  it.each([
    ["vazio", ""],
    ["sem barra", "empresas"],
    ["outro site", "https://evil.example/empresas"],
    ["esquema sem barra", "javascript:alert(1)"],
    ["duas barras", "//evil.example"],
    ["duas barras no meio", "/empresas//evil.example"],
    ["duas barras depois do prefixo", "/plataforma//evil.example"],
    ["dois pontos", "/../inicio"],
    ["dois pontos depois do prefixo", "/plataforma/../inicio"],
    ["dois pontos codificados", "/%2e%2e/inicio"],
    ["dois pontos codificados duas vezes", "/%252e%252e/inicio"],
    ["barra invertida", "/\\evil.example"],
    ["barra invertida codificada", "/%5Cevil.example"],
    ["duas barras codificadas", "/%2F%2Fevil.example"],
    ["duas barras codificadas duas vezes", "/%252F%252Fevil.example"],
    ["esquema", "/javascript:alert(1)"],
    ["esquema codificado", "/javascript%3Aalert(1)"],
    ["quebra de linha", "/x\r\nLocation: https://evil.example"],
    ["codificação quebrada", "/%E0%A4%A"],
    ["rota de entrada", "/entrar"],
    ["rota de entrada com consulta", "/entrar?proximo=/empresas"],
    ["rota de entrada em maiúsculas", "/ENTRAR"],
    ["rota de entrada codificada", "/%65ntrar"],
    ["rota de entrada antiga", "/plataforma/entrar"],
    ["convite", "/convite"],
    ["convite com fragmento", "/convite#token"],
    ["prefixo repetido e entrada", "/plataforma/plataforma/entrar"],
    ["prefixo repetido e convite", "/plataforma/plataforma/plataforma/convite"],
    ["prefixo codificado e entrada", "/%70lataforma/entrar"],
    ["api", "/api/x"],
    ["api da plataforma", "/api/plataforma/auth/eu/"],
    ["estáticos do Next", "/_next/static/x.js"],
  ])("ignora %s", (_nome, valor) => {
    expect(proximoSeguro(valor)).toBeNull();
  });

  it("tira o prefixo repetido de rota válida", () => {
    expect(proximoSeguro("/plataforma/plataforma/empresas?busca=x")).toBe("/empresas?busca=x");
  });

  it("não confunde rota parecida com a de entrada", () => {
    expect(proximoSeguro("/entrarx")).toBe("/entrarx");
    expect(proximoSeguro("/apiary")).toBe("/apiary");
  });

  it("ignora nulo e indefinido", () => {
    expect(proximoSeguro(null)).toBeNull();
    expect(proximoSeguro(undefined)).toBeNull();
  });

  it("monta o login com o caminho de volta", () => {
    expect(loginComProximo("/empresas?codigo=x")).toBe("/entrar?proximo=%2Fempresas%3Fcodigo%3Dx");
    expect(loginComProximo("/plataforma/empresas")).toBe("/entrar?proximo=%2Fempresas");
    expect(loginComProximo("/")).toBe("/entrar");
    expect(loginComProximo("/entrar")).toBe("/entrar");
    expect(loginComProximo("//evil")).toBe("/entrar");
  });
});
