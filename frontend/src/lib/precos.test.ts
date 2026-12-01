// T-522 F2 · Extras (LOC-02): só formata e converte o que a pessoa digita.
import { describe, expect, it } from "vitest";
import { reaisDoCentavos, ROTULO_DA_COBRANCA } from "./precos";

describe("lib/precos", () => {
  it("loc_02_reais_e_centavos: 300 vira 3,00 e 5490 vira 54,90", () => {
    expect(reaisDoCentavos(300)).toBe("3,00");
    expect(reaisDoCentavos(5490)).toBe("54,90");
  });

  it("loc_02_rotulos_da_cobranca: Por período e Única, como na tela", () => {
    expect(ROTULO_DA_COBRANCA).toEqual({ por_periodo: "Por período", unica: "Única" });
  });
});
