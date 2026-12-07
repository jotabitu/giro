// Filtro "Empresa" da Auditoria da plataforma (T-525, AUD-02): lista de opções sem cortar empresas em silêncio.
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { OpcoesDeEmpresa } from "./SeletorDeEmpresa";

const empresas = [
  { id: 1, nome_exibicao: "Moto Rápida", cnpj: "11222333000181" },
  { id: 2, nome_exibicao: null, cnpj: "44555666000199" },
];
const html = (p: Partial<Parameters<typeof OpcoesDeEmpresa>[0]> = {}) =>
  renderToStaticMarkup(
    <OpcoesDeEmpresa
      empresas={empresas}
      haMais={false}
      busca=""
      aoEscolher={() => {}}
      {...p}
    />,
  );

describe("OpcoesDeEmpresa", () => {
  it("test_aud_02_todas_primeiro_e_apagada_pelo_cnpj", () => {
    const h = html();
    expect(h.indexOf("Todas as empresas")).toBeLessThan(
      h.indexOf("Moto Rápida"),
    );
    expect(h).toContain("Dados apagados · 44.555.666/0001-99");
  });

  it("marca a empresa escolhida, ou 'Todas' quando não há filtro", () => {
    expect(html({ selecionada: 1 })).toMatch(
      /aria-selected="true"[^>]*><button[^>]*>Moto Rápida/,
    );
    expect(html()).toMatch(
      /aria-selected="true"[^>]*><button[^>]*>Todas as empresas/,
    );
  });

  it("test_aud_02_avisa_quando_ha_mais_empresas_do_que_a_primeira_pagina", () => {
    expect(html({ haMais: true })).toContain(
      "Há mais empresas. Digite o nome, o subdomínio ou o CNPJ para achar a que você procura.",
    );
    expect(html()).not.toContain("Há mais empresas");
  });

  it("sem resultado, diz que a busca não achou", () => {
    expect(html({ empresas: [], busca: "xyz" })).toContain(
      "Nenhuma empresa com essa busca.",
    );
  });
});
