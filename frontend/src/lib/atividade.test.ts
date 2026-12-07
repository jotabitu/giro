import { describe, expect, it } from "vitest";
import { emUso, LIMITE_DE_USO_MS } from "./atividade";

describe("painel em uso (ADR 0046, item 2)", () => {
  const agora = 1_000_000_000;

  it("gesto recente com a aba à vista é uso", () => {
    expect(emUso(agora - 60_000, agora, true)).toBe(true);
  });

  it("passado o limite sem gesto, não é uso: a aba esquecida não mantém a sessão viva", () => {
    expect(emUso(agora - LIMITE_DE_USO_MS, agora, true)).toBe(false);
    expect(emUso(agora - 2 * 60 * 60_000, agora, true)).toBe(false);
  });

  it("aba escondida não é uso, mesmo com gesto recente", () => {
    expect(emUso(agora - 1_000, agora, false)).toBe(false);
  });

  it("o limite cabe dentro da hora sem uso que derruba a sessão", () => {
    expect(LIMITE_DE_USO_MS).toBeLessThan(60 * 60_000);
  });
});
