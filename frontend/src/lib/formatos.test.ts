import { describe, expect, it } from "vitest";
import { dataCompleta, dataCurta, dinheiro, dinheiroSemZeros, dinheiroSemZerosOuTraco, extremosCurtos, periodoCurto, saudacao } from "./formatos";

describe("formatos", () => {
  it("dinheiro em centavos", () => {
    expect(dinheiro(125000)).toBe("R$ 1.250,00");
  });

  it("dinheiro sem zeros só tira ,00 e nunca arredonda", () => {
    expect(dinheiroSemZeros(987000)).toBe("R$ 9.870");
    expect(dinheiroSemZeros(32950)).toBe("R$ 329,50");
    expect(dinheiroSemZeros(5)).toBe("R$ 0,05");
  });

  it("data curta de lista e completa de formulário", () => {
    expect(dataCurta("2026-10-06")).toBe("06 out");
    expect(dataCompleta("2026-10-06")).toBe("06/10/2026");
  });

  it("período curto: o ano só aparece quando os extremos são de anos diferentes", () => {
    expect(periodoCurto("2026-10-07", "2026-10-14")).toBe("07 out a 14 out");
    expect(periodoCurto("2026-12-27", "2028-12-24")).toBe("27 dez 2026 a 24 dez 2028");
  });

  it("extremos curtos do período, para o cabeçalho da ficha (T-546)", () => {
    expect(extremosCurtos("2026-10-07", "2026-10-14")).toEqual(["07 out", "14 out"]);
    expect(extremosCurtos("2026-06-05T12:00:00Z", "2028-06-05T12:00:00Z")).toEqual(["05 jun 2026", "05 jun 2028"]);
  });

  it("saudação pela hora de Brasília", () => {
    expect(saudacao(new Date("2026-10-07T12:00:00Z"))).toBe("Bom dia");
    expect(saudacao(new Date("2026-10-07T18:00:00Z"))).toBe("Boa tarde");
    expect(saudacao(new Date("2026-10-07T23:00:00Z"))).toBe("Boa noite");
  });
});

import { celular, km, mascaraCnpj, mascaraCpf, mascaraCelular, mesAno, percentual, placa, placaSemQuebra, codigoSemQuebra } from "./formatos";

describe("formatos de lista", () => {
  it("km, placa e mês", () => {
    expect(km(12430)).toBe("12.430 km");
    expect(placa("SAK1D39")).toBe("SAK-1D39");
    expect(mesAno("2026-03-04")).toBe("mar 2026");
    expect(percentual("86.00")).toBe("86%");
  });

  it("T-467: codigoSemQuebra troca só o hífen do código legível e deixa o resto quebrar", () => {
    expect(codigoSemQuebra("Recibo da devolução da LOC-2812")).toBe("Recibo da devolução da LOC‑2812");
    expect(codigoSemQuebra("VEN-0177, OS-118, FAT-2209 e MOV-0001")).toBe("VEN‑0177, OS‑118, FAT‑2209 e MOV‑0001");
    expect(codigoSemQuebra("Contrato de locação semanal · fim-de-semana")).toBe("Contrato de locação semanal · fim-de-semana");
  });

  it("T-459: placaSemQuebra troca só o hífen da placa (e de código no mesmo formato, como LOC-2841) e deixa o resto quebrar", () => {
    expect(placaSemQuebra("Galeria do veículo · QXA-4B21")).toBe("Galeria do veículo · QXA‑4B21");
    expect(placaSemQuebra("SAK-1234 e SAK-1D39")).toBe("SAK‑1234 e SAK‑1D39");
    expect(placaSemQuebra("Avaria 1 · 2 de 2 · fim-de-semana")).toBe("Avaria 1 · 2 de 2 · fim-de-semana");
  });

  it("máscaras de documento e celular", () => {
    expect(mascaraCpf("12345678909")).toBe("123.456.789-09");
    expect(mascaraCnpj("11222333000181")).toBe("11.222.333/0001-81");
    expect(mascaraCelular("85988771203")).toBe("(85) 98877-1203");
    expect(celular("85988771203")).toBe("(85) 98877-1203");
  });
});

describe("dinheiroSemZerosOuTraco (D-04, D-06)", () => {
  it("valor ausente da API vira traço, nunca R$ 0", () => {
    expect(dinheiroSemZerosOuTraco(null)).toBe("—");
    expect(dinheiroSemZerosOuTraco(undefined)).toBe("—");
    expect(dinheiroSemZerosOuTraco(0)).toBe(dinheiroSemZeros(0));
    expect(dinheiroSemZerosOuTraco(134700)).toBe("R$ 1.347");
  });
});
