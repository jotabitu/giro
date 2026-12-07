import { describe, expect, it } from "vitest";
import { hrefDoCartao, mesPorExtenso, nomeDaEmpresa, quandoFoi, taxaDeCancelamento, tomDaSituacao, ultimoAcesso } from "./painel-plataforma";

describe("textos do painel da plataforma", () => {
  it("o tom da situação vem da API; perigo é o crítico do selo (IMP-05)", () => {
    expect(tomDaSituacao("perigo")).toBe("critico");
    expect(tomDaSituacao("alerta")).toBe("alerta");
    expect(tomDaSituacao("info")).toBe("info");
    expect(tomDaSituacao("sucesso")).toBe("sucesso");
    expect(tomDaSituacao("qualquer")).toBe("neutro");
  });

  it("a empresa apagada mostra o CNPJ no lugar do nome (AUD-08)", () => {
    expect(nomeDaEmpresa({ nome_exibicao: "Moto Rápida", cnpj: "12345678000195" })).toBe("Moto Rápida");
    expect(nomeDaEmpresa({ nome_exibicao: null, cnpj: "98765432000110" })).toBe("98.765.432/0001-10");
    expect(nomeDaEmpresa({ nome_exibicao: null, cnpj: null })).toBe("Empresa apagada");
  });

  it("cada cartão da Visão geral abre a lista filtrada pelo mesmo código (PLT-10)", () => {
    expect(hrefDoCartao("fatura_atrasada")).toBe("/plataforma/empresas?codigo=fatura_atrasada");
  });

  it("a taxa de cancelamento vem em texto decimal; sem foto do mês, traço (PLT-10)", () => {
    expect(taxaDeCancelamento("0.00")).toBe("0,00%");
    expect(taxaDeCancelamento("1.60")).toBe("1,60%");
    expect(taxaDeCancelamento(null)).toBe("—");
  });

  it("o último acesso diz Hoje no dia de hoje e a data nos outros; sem acesso, traço", () => {
    const agora = new Date("2026-10-07T15:00:00Z");
    expect(ultimoAcesso("2026-10-07T12:12:00Z", agora)).toBe("Hoje, 09:12");
    expect(ultimoAcesso("2026-10-06T21:30:00Z", agora)).toBe("06 out, 18:30");
    expect(ultimoAcesso(null, agora)).toBe("—");
  });

  it("a linha de apoio dos cartões da auditoria: hoje com a hora, ontem, ou nada", () => {
    const agora = new Date("2026-10-07T15:00:00Z");
    expect(quandoFoi("2026-10-07T11:02:00Z", agora)).toBe("hoje, 08:02");
    expect(quandoFoi("2026-10-06T21:10:00Z", agora)).toBe("ontem");
    expect(quandoFoi(null, agora)).toBeUndefined();
  });

  it("o mês da Visão geral por extenso", () => {
    expect(mesPorExtenso("2026-10-01")).toBe("Outubro de 2026");
  });
});
