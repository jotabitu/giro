import { describe, expect, it } from "vitest";
import { CHAVE_DO_TEMA, preferenciaValida, resolverTema, SCRIPT_DO_TEMA_INICIAL } from "./tema";
import { cores } from "./tokens";

describe("tema por pessoa (USR-16)", () => {
  it("test_usr_16_resolve_claro_escuro_e_do_sistema", () => {
    expect(resolverTema("claro", true)).toBe("light");
    expect(resolverTema("escuro", false)).toBe("dark");
    expect(resolverTema("sistema", true)).toBe("dark");
    expect(resolverTema("sistema", false)).toBe("light");
  });

  it("test_usr_16_valor_desconhecido_cai_em_claro", () => {
    for (const v of [undefined, null, "", "azul", 3]) {
      expect(preferenciaValida(v)).toBe("claro");
      expect(resolverTema(v, true)).toBe("light");
    }
  });

  it("test_usr_16_script_inicial_le_so_a_chave_do_aparelho", () => {
    expect(SCRIPT_DO_TEMA_INICIAL).toContain(`"${CHAVE_DO_TEMA}"`);
    expect(SCRIPT_DO_TEMA_INICIAL).toContain("prefers-color-scheme: dark");
    expect(SCRIPT_DO_TEMA_INICIAL).not.toContain("${");
    expect(() => new Function(SCRIPT_DO_TEMA_INICIAL)).not.toThrow();
  });

  it("o tema escuro tem os mesmos tokens do claro e texto legível sobre a superfície", () => {
    expect(Object.keys(cores.dark)).toEqual(Object.keys(cores.light));
    expect(cores.dark.ink).not.toBe(cores.light.ink);
    expect(cores.dark.surface).not.toBe(cores.light.surface);
  });
});
